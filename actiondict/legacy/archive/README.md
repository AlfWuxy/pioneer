# September 2026 dictionary experiments

[loops.json](loops.json) preserves the rule changes in five historical experiments. The [V2 rule table](../rules_v2.json) supplies the starting order and the nine-word limit. Apply each snapshot in sequence, replacing entries by `rule_id` in place, then appending new entries in order.

| Loop | Rules | Lexical change | Historical matcher change |
|---|---:|---|---|
| 0 | 339 | V2 | V2 baseline |
| 1 | 339 | None | Segmentation and resident conditions |
| 2 | 339 | Replace 26 rules, with 25 action and 19 object patterns changed | Phrase-boundary gap and extra pair checks |
| 3 | 342 | Append plumbing, building plans and emergency rent relief | Context and service checks |
| 4 | 342 | None | Actor and action relation checks |

Only loop 0 can be run here, using `V2`. The remaining entries preserve rule history. Their matchers also changed, even where two consecutive tables are identical. The V2 first-token gap applies to loops 0 and 1. Loops 2 through 4 counted words between the two phrase boundaries.

To reconstruct the ordered lexical tables in memory, run this Python snippet from the repository root.

```python
import json
from pathlib import Path

folder = Path("actiondict/legacy")
history = json.loads((folder / "archive/loops.json").read_text(encoding="utf-8"))
base = json.loads((folder / history["base"]).read_text(encoding="utf-8"))
rules = {r["rule_id"]: r for r in base["rules"]}
tables = {}
for step in history["snapshots"]:
    rules.update((r["rule_id"], r) for r in step["replace"] + step["append"])
    tables[step["loop"]] = list(rules.values())
    assert len(rules) == step["n_rules"]
```
