"""Build an inspectable review from real demo files and render the actual Qt UI."""

import argparse
from datetime import datetime, timezone
import html
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def build_review(workspace, output):
    from pxr import Usd
    from domino_upd.run_workspace import RunWorkspace
    from domino_upd.run_evidence import build_evidence_bundle, render_run_html
    from integrations.houdini.domino_upd_houdini import UsdSource, prepare_request
    workspace, output = Path(workspace).resolve(strict=True), Path(output).absolute()
    if output.exists():
        raise FileExistsError("Choose a new review output directory.")
    if not (workspace / "README.txt").read_text(encoding="utf-8").startswith("Copperline |"):
        raise ValueError("Use a generated Copperline workspace; this tool is demo-only.")
    history = RunWorkspace(workspace)
    output.mkdir(parents=True)
    dataset = {"observed_at": datetime.now(timezone.utc).isoformat(), "workspace": str(workspace), "runs": {}}
    for version in ("original", "corrected"):
        filename = workspace / f"{version}.usda"
        stage = Usd.Stage.Open(str(filename), load=Usd.Stage.LoadNone)
        source = UsdSource(lambda frame, value=stage: value, kind="usd_file", label=str(filename))
        for product in ("Beauty", "Utility"):
            requirements = workspace / f"contracts/{product.lower()}.json"
            context = {"workspace": str(workspace), "requirements": str(requirements), "port": 8767}
            prepared = prepare_request(context, source=source, product_path=f"/Render/Products/{product}")
            created = history.run_houdini(**prepared["payload"])
            record = history.load(created["id"])
            evidence = {str(frame["frame"]): history.frame_preview(record["id"], frame["frame"])
                        for frame in record["report"]["sequences"][0]["frames"]}
            key = version + "_" + product.lower()
            dataset["runs"][key] = {"record": record, "frames": evidence,
                "context": {"project": "COPPERLINE", "shot": "CLP_010", "task": "Lighting",
                    "source": f"{version}.usda · {product}", "output_pattern": prepared["payload"]["output_pattern"],
                    "requirements": str(requirements), "requirements_source": "receiver contract"}}
            (output / f"{key}.html").write_text(render_run_html(record), encoding="utf-8")
            (output / f"{key}.zip").write_bytes(build_evidence_bundle(record))
    (output / "observations.json").write_text(json.dumps(dataset, indent=2), encoding="utf-8")
    _render_widgets(dataset, output)
    data = json.dumps(dataset).replace("<", "\\u003c").replace("&", "\\u0026")
    (output / "review.html").write_text(_page(data), encoding="utf-8")
    return {key: item["record"]["report"]["status"] for key, item in dataset["runs"].items()}


def _render_widgets(dataset, output):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6 import QtGui, QtWidgets
    from integrations.shared.domino_upd_widgets import DeliveryPanel
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    for name in ("segoeui.ttf", "seguisb.ttf", "consola.ttf"):
        font = Path("C:/Windows/Fonts") / name
        if font.exists():
            QtGui.QFontDatabase.addApplicationFont(str(font))
    app.setFont(QtGui.QFont("Segoe UI", 10))
    for key, item in dataset["runs"].items():
        for variant, width, height in (("review", 1040, 840), ("compact", 640, 1040)):
            panel = DeliveryPanel("Qt component preview", variant=variant)
            panel.set_context(item["context"])
            panel.set_result(item["record"])
            selected = str(panel.selected_frame)
            panel.set_frame_evidence(item["frames"][selected])
            panel.resize(width, height)
            panel.show()
            app.processEvents()
            panel.grab().save(str(output / f"{key}-{variant}.png"))
            panel.close()
            app.processEvents()
    # The missing image is deliberately shown as absent, not replaced with an illustration.
    item = dataset["runs"]["original_beauty"]
    missing = next((value for value in item["frames"].values() if not value["exists"]), None)
    if missing:
        panel = DeliveryPanel("Qt component preview")
        panel.set_context(item["context"])
        panel.set_result(item["record"])
        panel.set_frame_evidence(missing)
        panel.resize(1040, 840)
        panel.show()
        app.processEvents()
        panel.grab().save(str(output / "missing-frame-review.png"))
        panel.close()


def _page(data):
    return r'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Copperline delivery review · Domino UPD</title>
<style>
:root{color-scheme:dark;font-family:Segoe UI,Arial,sans-serif;background:#181d25;color:#e6edf5}*{box-sizing:border-box}body{margin:0}main{max-width:1320px;margin:auto;padding:38px 32px}header{display:flex;justify-content:space-between;gap:24px;align-items:start;margin-bottom:28px}.eyebrow{color:#9bb5cf;font-size:11px;letter-spacing:2px;font-weight:600}h1{font-size:32px;font-weight:500;margin:8px 0}p{color:#aab9cc;line-height:1.6;margin:5px 0}.tag{padding:7px 12px;background:#2c3746;border-radius:4px;color:#bfd6ee;font-size:12px}.controls{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:24px 0 18px}select,button,a.button{font:inherit;font-size:14px;background:#293441;color:#e5edf8;border:1px solid #4b5a70;border-radius:5px;padding:10px 14px}button,a{cursor:pointer}select:focus,button:focus,a:focus{outline:2px solid #9bc6ef;outline-offset:3px}a{color:#a6cbee}.status{padding:17px 20px;border-left:4px solid #efa373;background:#28323d;display:flex;justify-content:space-between;gap:20px;align-items:center;border-radius:4px;margin-bottom:20px}.status.pass{border-color:#83c6b1}.status strong{font-size:21px;font-weight:500}.grid{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:24px}.image-wrap{background:#101721;border:1px solid #34465a;border-radius:6px;overflow:hidden;aspect-ratio:16/9;display:grid;place-items:center}.image-wrap img{display:block;width:100%;height:100%;object-fit:contain}.missing{font-size:23px;color:#f0bc94;text-align:center;line-height:1.5}.strip{display:grid;grid-template-columns:repeat(8,1fr);gap:7px;margin-top:12px}.frame{padding:10px 4px;background:#2e443e;border-color:#45675b;color:#c4e8d9}.frame.fail{background:#4b3931;border-color:#8a5b41;color:#f0c8ac}.frame.selected{outline:2px solid #bdd9f4;outline-offset:1px}.caption{display:flex;justify-content:space-between;gap:12px;margin:10px 0 22px;font-size:12px;color:#afbed1}.sidebar{min-width:0}.sidebar h2{font-size:16px;font-weight:500;margin:0 0 12px}.finding{background:#302d2d;border-left:3px solid #d49a74;padding:12px;margin-bottom:12px;line-height:1.5}.fact{border-top:1px solid #3a4758;padding:13px 0}.fact label{display:block;color:#8fabc6;font-size:11px;letter-spacing:1px;margin-bottom:6px}.fact div{font-size:13px;line-height:1.6;overflow-wrap:anywhere}.digest{font-family:Consolas,monospace;font-size:12px}.actions{display:flex;gap:9px;flex-wrap:wrap;margin-top:18px}.button{text-decoration:none}.notes{margin-top:35px;padding-top:24px;border-top:1px solid #3a4758;display:grid;grid-template-columns:1fr 1fr;gap:32px}.notes h2{font-size:18px;font-weight:500;margin:0 0 12px}.notes code{font-size:12px;color:#c0d9f2}.notes ol{padding-left:22px;color:#aab9cc;line-height:1.8}.details{margin:24px 0}summary{color:#c3d6eb;cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#202933;padding:16px;border-radius:5px;color:#bfd0e4;font-size:12px}footer{font-size:12px;color:#8799b0;margin-top:28px}.preview-links{display:flex;gap:16px;margin-top:12px;font-size:13px}@media(max-width:900px){.grid{grid-template-columns:1fr}.sidebar{display:grid;grid-template-columns:1fr 1fr;gap:16px}.notes{grid-template-columns:1fr}header{flex-wrap:wrap}}@media(max-width:500px){main{padding:24px 16px}.sidebar{grid-template-columns:1fr}.strip{grid-template-columns:repeat(4,1fr)}.status{align-items:start;flex-direction:column}h1{font-size:26px}}
</style><main>
<header><div><div class="eyebrow">DOMINO UPD / DELIVERY CONFORMANCE</div><h1>Copperline · Orbital pump assembly</h1><p>A visual inspection of files, frames, and receiver requirements.</p></div><span class="tag">Synthetic scene · CPU reference render</span></header>
<div class="controls"><label>Delivery <select id="version"><option value="original">Original handoff</option><option value="corrected">Corrected delivery</option></select></label><label>Product <select id="product"><option value="beauty">Beauty</option><option value="utility">Utility · normals + depth</option></select></label><button id="play" aria-pressed="false">Play frames</button></div>
<div id="status" class="status"><strong id="outcome"></strong><span id="counts"></span></div>
<div class="grid"><section><div class="image-wrap" id="image"></div><div class="strip" id="frames"></div><div class="caption"><span id="caption"></span><span>Actual EXR pixels · inspection display transform</span></div><div class="preview-links"><a id="qtReview">Wide Qt interface</a><a id="qtCompact">Embedded Qt interface</a></div></section><aside class="sidebar"><section><h2>Recorded findings</h2><div id="findings"></div><div class="fact"><label>RECEIVER EXPECTS</label><div id="expected"></div></div></section><section><h2>Observed file</h2><div class="fact"><label>FRAME / HEADER</label><div id="header"></div></div><div class="fact"><label>FILE PATH</label><div id="path"></div></div><div class="fact"><label>SHA-256</label><div id="hash" class="digest"></div></div></section></aside></div>
<div class="actions"><a id="report" class="button">Saved HTML report ↗</a><a id="zip" class="button">Evidence ZIP</a><a href="observations.json" class="button">Raw observations JSON</a></div>
<details class="details"><summary>Inspect the recorded frame evidence</summary><pre id="raw"></pre></details>
<div class="notes"><section><h2>What this demonstrates</h2><p>The images are decoded from floating-point OpenEXR files. The statuses above come from the ordinary validator using independent receiver JSON files. Changing the delivery switches between separate saved checks; it does not manufacture a different result.</p><p>The source USD scene contains the assembly, materials, camera animation, lights, and render products. <code>scene.usda</code> uses separate <code>karma/images</code> outputs for native rendering. These reference pixels were rendered by the included CPU renderer, not Karma.</p></section><section><h2>Challenge the check</h2><ol><li>Open the reported EXR or inspect its channels independently.</li><li>Change a copy of the generated demo delivery. Pick a different frame or receiver rule.</li><li>Run Check delivery in the DCC or the ordinary CLI validator. The new saved result must follow the actual files.</li></ol><p>This page is a portable observation snapshot. The DCC inspector reads current disk files and labels changes separately from a saved result.</p></section></div><footer id="timestamp"></footer>
</main><script id="dataset" type="application/json">''' + data + r'''</script><script>
const data=JSON.parse(document.getElementById('dataset').textContent);let selected=null,playback=null;
const el=id=>document.getElementById(id);const text=(id,value)=>el(id).textContent=value;
function stopPlayback(){clearInterval(playback);playback=null;text('play','Play frames');el('play').setAttribute('aria-pressed','false');}
function render(){const key=el('version').value+'_'+el('product').value,item=data.runs[key],record=item.record,report=record.report,frames=report.sequences[0].frames;
if(!frames.some(f=>f.frame===selected))selected=(frames.find(f=>f.status!=='pass'&&f.code!=='missing')||frames.find(f=>f.code!=='missing')||frames[0]).frame;
const frame=frames.find(f=>f.frame===selected),evidence=item.frames[String(selected)],failed=frames.filter(f=>f.status!=='pass');
el('status').className='status '+report.status;text('outcome',report.status==='pass'?'Technical checks passed':'Delivery needs attention');text('counts',frames.filter(f=>f.status==='pass').length+' / '+frames.length+' frames passed · '+failed.length+' finding'+(failed.length===1?'':'s'));
el('image').replaceChildren();if(evidence.preview_data_url){const image=new Image();image.src=evidence.preview_data_url;image.alt='Actual '+el('product').value+' EXR frame '+selected;el('image').append(image);}else{const m=document.createElement('div');m.className='missing';m.textContent=evidence.exists?'Preview unavailable':'Frame '+selected+' is missing';el('image').append(m);}
el('frames').replaceChildren();frames.forEach(f=>{const b=document.createElement('button');b.className='frame '+f.status+(f.frame===selected?' selected':'');b.textContent=f.frame;b.setAttribute('aria-label','Frame '+f.frame+', '+f.code);b.onclick=()=>{stopPlayback();selected=f.frame;render();};el('frames').append(b);});
text('caption','FRAME '+selected+' · '+(evidence.preview_transform||'No file preview'));el('findings').replaceChildren();if(!failed.length){const p=document.createElement('p');p.textContent='No receiver-conformance findings.';el('findings').append(p);}failed.forEach(f=>{const div=document.createElement('div');div.className='finding';const missing=(f.expected?.channels||[]).filter(c=>!(f.observed?.channels||[]).includes(c));div.textContent='Frame '+f.frame+' · '+(f.code==='missing'?'file missing':f.code==='header_mismatch'&&missing.length?'missing channel '+missing.join(', '):f.code.replaceAll('_',' '));el('findings').append(div);});
text('expected',frames[0].frame+'–'+frames.at(-1).frame+' · '+frame.expected.width+' × '+frame.expected.height+' · '+frame.expected.channels.join(' ')+' · '+frame.expected.color_interop_id);
text('header',evidence.exists?(evidence.width+' × '+evidence.height+' · '+evidence.channels.join(' ')+' · '+(evidence.metadata.colorInteropID||'no color ID')):'No file at the expected path');text('path',evidence.path);text('hash',evidence.sha256||'No file digest: frame missing');
text('raw',JSON.stringify({...evidence,preview_data_url:evidence.preview_data_url?'[actual PNG pixels omitted from this text view]':null},null,2));el('report').href=key+'.html';el('zip').href=key+'.zip';el('qtReview').href=key+'-review.png';el('qtCompact').href=key+'-compact.png';text('timestamp','Observed '+data.observed_at+' · Saved run '+record.id+' · Native DCC acceptance remains separate.');}
el('version').onchange=()=>{stopPlayback();render();};el('product').onchange=()=>{stopPlayback();selected=null;render();};
el('play').onclick=()=>{if(playback){stopPlayback();return;}text('play','Pause');el('play').setAttribute('aria-pressed','true');playback=setInterval(()=>{const frames=data.runs[el('version').value+'_'+el('product').value].record.report.sequences[0].frames,index=frames.findIndex(f=>f.frame===selected);selected=frames[(index+1)%frames.length].frame;render();},250);};render();
</script></html>'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.absolute()
    if not output.is_relative_to(ROOT / "artifacts"):
        parser.error("Choose a new review directory under artifacts.")
    print(json.dumps(build_review(args.workspace, output), indent=2))


if __name__ == "__main__":
    main()
