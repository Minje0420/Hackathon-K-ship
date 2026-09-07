"""Run both presentations without an API key; persist reviewable JSON snapshots."""
from __future__ import annotations
import argparse
import asyncio
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from kship.core.service import KshipService
from kship.models.runtime import RunRequest


async def demo(scenario: str, output: Path):
    service=KshipService()
    output.mkdir(parents=True,exist_ok=True)
    runs=[]
    for name, package, object_id in [("A","WP-A","WELD-301"),("B","WP-B","PIPE-101")]:
        if scenario not in {"all",name}:
            continue
        result=await service.run(RunRequest(work_package_id=package,object_id=object_id))
        path=output/f"scenario_{name}.json"
        path.write_text(result.model_dump_json(indent=2),encoding="utf-8")
        record={"scenario":name,"object":object_id,"run_id":result.run_id,"status":result.status,
                "counts":result.counts,"analyzers":{a.analyzer_id:a.status for a in result.analyzer_states},
                "evidence_nodes":len(result.retrieved_nodes),"output":str(path)}
        runs.append(record)
        print(json.dumps(record,ensure_ascii=False))
    return runs


if __name__ == "__main__":
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario",choices=["A","B","all"],default="all")
    parser.add_argument("--output-dir",type=Path,default=ROOT/"reports"/"demo_runs")
    args=parser.parse_args()
    asyncio.run(demo(args.scenario,args.output_dir))
