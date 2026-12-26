"""Actual read-only receipt summary adapter. No media access or queue effects."""
import importlib.util,time
from ops_production import hexv,digest,need
def run_receipt_summary(graph,job,data_root,expected_audit_sha,cold=False):
 hexv(expected_audit_sha);op="receipt_summary_r5.summary";row=graph._current(op)
 # Load the exact registered module; its existing function validates explicit audit pin.
 spec=importlib.util.spec_from_file_location("orfeu_verified_receipt_summary",graph.programa/row["module"]);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 params_sha=digest({"audit_sha":expected_audit_sha})
 actual={}
 def planner():return ["verify_source","call_operation","verify_result"]
 def verifier(plan):
  need(plan==["verify_source","call_operation","verify_result"],"recipe mismatch")
  begin=time.perf_counter();result=module.summary(data_root);latency=(time.perf_counter()-begin)*1000
  ok=type(result) is dict and result.get("available") is True and result.get("audit_sha256")==expected_audit_sha and result.get("current_execution") is False and result.get("training") is False
  graph._current(op)
  actual.update(result)
  # Genuine operational measures from this one successful invocation only.
  # Coverage is receipt verification completeness, never audio coverage.
  metrics=None
  required=("available","audit_sha256","unique_processed","verified_sha","current_execution","training")
  if ok and type(result.get("unique_processed")) is int and result["unique_processed"]>0 and type(result.get("verified_sha")) is int and 0<=result["verified_sha"]<=result["unique_processed"] and 0<=latency<=1000:
   metrics={"checksum_ok":True,"metadata_ratio":sum(k in result for k in required)/len(required),"coverage_ratio":result["verified_sha"]/result["unique_processed"],"latency_ms":latency,"retry_count":0,"worker_error":False}
  return {"verified":bool(ok),"result_sha":digest(result),"metrics":metrics}
 receipt=graph.execute_verified(op,job,params_sha,planner,verifier,cold)
 return {"receipt":receipt,"summary":actual if not receipt["duplicate"] else None}
