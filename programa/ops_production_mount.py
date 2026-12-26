"""Explicit opt-in production consultive mount. No QA fixtures, model seed, or media."""
import os
from pathlib import Path
from ops_production import ProductionOps,need
from ops_production_api import blueprint
def mount_production_ops(app,data_root,programa_root):
 if os.environ.get("ORFEU_OPS_COGNITIVE")!="1":return None
 raw=Path(data_root);need(raw.is_absolute(),"approved ORFEU data root required")
 profile=raw.resolve();programa=Path(programa_root).resolve();need(profile.is_dir() and programa.is_dir(),"existing profile/module root required")
 folder=profile/"dados_aprendizado"/"ops-production";need(folder.resolve().is_relative_to(profile),"profile escape");folder.mkdir(parents=True,exist_ok=True)
 store=ProductionOps(folder/"operational.sqlite",programa)
 app.register_blueprint(blueprint(store));return store
