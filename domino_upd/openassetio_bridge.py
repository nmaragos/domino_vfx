"""Resolve a synthetic Domino delivery through an in-process OpenAssetIO manager.

The private delivery trait carries a concrete entity reference and the path of its
delivery root relative to the catalog directory.
"""

import re

from openassetio import EntityReference, access, errors, hostApi, log, managerApi, trait


_ErrorCode = errors.BatchElementError.ErrorCode
_REFERENCE_PREFIX = "domino://shot/"
_REFERENCE_PATTERN = re.compile(re.escape(_REFERENCE_PREFIX) + r"(?:current|v[0-9]{3})")
_DELIVERY_TRAIT = "org.domino.upd.delivery"
_RESOLVED_REFERENCE = "resolvedReference"
_RELATIVE_ROOT = "relativeRoot"


class _DeliveryHost(hostApi.HostInterface):
    def identifier(self):
        return "org.domino.upd.receiver"

    def displayName(self):
        return "Domino delivery receiver"


class _SyntheticManager(managerApi.ManagerInterface):
    def __init__(self, current_version: str, versions: dict[str, str]):
        super().__init__()
        self._current_version = current_version
        self._versions = versions

    def identifier(self):
        return "org.domino.upd.synthetic"

    def displayName(self):
        return "Domino synthetic delivery manager"

    def hasCapability(self, capability):
        return capability in {
            self.Capability.kEntityReferenceIdentification,
            self.Capability.kManagementPolicyQueries,
            self.Capability.kEntityTraitIntrospection,
            self.Capability.kResolution,
        }

    def isEntityReferenceString(self, entityReferenceString, hostSession):
        return _REFERENCE_PATTERN.fullmatch(entityReferenceString) is not None

    def managementPolicy(self, traitSets, policyAccess, context, hostSession):
        return [
            trait.TraitsData(requested & {_DELIVERY_TRAIT})
            if policyAccess == access.PolicyAccess.kRead
            else trait.TraitsData()
            for requested in traitSets
        ]

    def _lookup(
        self, reference: EntityReference, read_access: bool
    ) -> tuple[str, str] | errors.BatchElementError:
        if not read_access:
            return errors.BatchElementError(
                _ErrorCode.kEntityAccessError, "Synthetic deliveries support read access."
            )

        version = reference.toString().removeprefix(_REFERENCE_PREFIX)
        if version == "current":
            version = self._current_version
        relative_root = self._versions.get(version)
        if relative_root is None:
            return errors.BatchElementError(
                _ErrorCode.kEntityResolutionError,
                f"Delivery version {version!r} is absent from the synthetic catalog.",
            )
        return f"{_REFERENCE_PREFIX}{version}", relative_root

    def entityTraits(
        self,
        entityReferences,
        entityTraitsAccess,
        context,
        hostSession,
        successCallback,
        errorCallback,
    ):
        for index, reference in enumerate(entityReferences):
            delivery = self._lookup(reference, entityTraitsAccess == access.EntityTraitsAccess.kRead)
            if isinstance(delivery, errors.BatchElementError):
                errorCallback(index, delivery)
            else:
                successCallback(index, {_DELIVERY_TRAIT})

    def resolve(
        self,
        entityReferences,
        traitSet,
        resolveAccess,
        context,
        hostSession,
        successCallback,
        errorCallback,
    ):
        for index, reference in enumerate(entityReferences):
            delivery = self._lookup(reference, resolveAccess == access.ResolveAccess.kRead)
            if isinstance(delivery, errors.BatchElementError):
                errorCallback(index, delivery)
                continue

            resolved_reference, relative_root = delivery
            result = trait.TraitsData()
            if _DELIVERY_TRAIT in traitSet:
                result.setTraitProperty(_DELIVERY_TRAIT, _RESOLVED_REFERENCE, resolved_reference)
                result.setTraitProperty(_DELIVERY_TRAIT, _RELATIVE_ROOT, relative_root)
            successCallback(index, result)


def resolve_reference(
    requested_reference: str, current_version: str, versions: dict[str, str]
) -> tuple[str, str, str]:
    """Return the concrete reference, catalog-relative root, and manager identifier."""
    host_session = managerApi.HostSession(managerApi.Host(_DeliveryHost()), log.ConsoleLogger())
    manager = hostApi.Manager(_SyntheticManager(current_version, versions), host_session)
    manager.initialize({})
    try:
        reference = manager.createEntityReference(requested_reference)
    except errors.InputValidationException as exc:
        raise ValueError(f"Invalid Domino delivery reference {requested_reference!r}.") from exc

    result = manager.resolve(
        reference,
        {_DELIVERY_TRAIT},
        access.ResolveAccess.kRead,
        manager.createContext(),
        hostApi.Manager.BatchElementErrorPolicyTag.kVariant,
    )
    if isinstance(result, errors.BatchElementError):
        raise LookupError(result.message)

    return (
        result.getTraitProperty(_DELIVERY_TRAIT, _RESOLVED_REFERENCE),
        result.getTraitProperty(_DELIVERY_TRAIT, _RELATIVE_ROOT),
        manager.identifier(),
    )
