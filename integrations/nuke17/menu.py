import os

from domino_upd_studio import bootstrap


def load_synthetic_demo():
    import nuke

    try:
        from domino_upd_demo import create_demo

        create_demo()
    except Exception as exc:
        nuke.message(f"Could not load the synthetic Domino UPD demo.\n\n{exc}")


bootstrap()

if os.environ.get("DOMINO_UPD_LAUNCHER_DEMO") == "1":
    import nuke

    nuke.menu("Nuke").addCommand("Domino UPD/Load synthetic demo", load_synthetic_demo)
