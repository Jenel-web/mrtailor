import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
from pathlib import Path

from app.config import load_config
from app.llm import LLMClient
from app.pipeline.parse_jd import parse_jd
from app.pipeline.rank import rank, select
from app.pipeline.rewrite import rewrite
from app.profile import load_profile

cfg = load_config()
if "--fast" in sys.argv:  # use the fast model for the rewrite step too (does not edit config.yaml)
    stages = {**cfg.llm.stage_models, "rewrite": "fast"}
    cfg = cfg.model_copy(update={"llm": cfg.llm.model_copy(update={"stage_models": stages})})
profile = load_profile(cfg.paths.profile, cfg)
llm = LLMClient(cfg)
jd = parse_jd(Path(sys.argv[1]).read_text(encoding="utf-8"), llm, cfg)
ranking = rank(jd, profile, llm, cfg)
selection = select(ranking, profile, cfg)
result = rewrite(selection, jd, profile, llm, cfg)

facts = {
    f.id: f for e in profile.education + profile.experience + profile.projects for f in e.facts
}
print("=" * 80)
for b in result.rewrite.bullets:
    print(f"\n[{b.id}]  {b.text}")
    print(f"   chars: {len(b.text)}  bold: {b.bold_phrases}")
    for fid in b.fact_ids:
        f = facts[fid]
        print(f"   <- {fid}: {f.did} | result: {f.result or '(none)'} | tech: {f.tech}")
    for fl in result.report.flags:
        if fl.bullet_id == b.id:
            print(f"   !! {fl.code} ({fl.severity}): {fl.message}")
if result.rewrite.summary:
    s = result.rewrite.summary
    print(f"\n[SUMMARY] {s.text}\n   <- {s.fact_ids}")
    for fl in result.report.flags:
        if fl.bullet_id == "summary":
            print(f"   !! {fl.code} ({fl.severity}): {fl.message}")
print("\nRUN-LEVEL FLAGS:", [(f.code, f.message) for f in ranking.flags])
print("REJECTS:", [(r.bullet_id, r.reason) for r in result.report.rejects])
print("NOTES:", result.notes)
print("SUGGESTIONS:", result.rewrite.suggestions)
print("RANK NOTES:", ranking.notes)
