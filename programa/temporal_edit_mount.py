"""Integration contract: caller supplies trusted authorized source manifests.
No scanning, importing, rendering, synthesis, media downloads or automatic playback."""
import os
from pathlib import Path
from temporal_edit import Registry,need
from temporal_edit_api import blueprint
def mount_temporal(app,source_root,authorized_rows):
 if os.environ.get("ORFEU_TEMPORAL_EDIT")!="1":return None
 root=Path(source_root).resolve();need(root.is_dir(),"authorized local source root required")
 registry=Registry(root,authorized_rows)
 app.register_blueprint(blueprint(registry))
 return registry
