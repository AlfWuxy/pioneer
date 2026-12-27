# Action Dictionary

An experimental, versioned dictionary for studying how news coverage of wildfire recovery describes actions residents can take.

This archival checkpoint contains the [September baseline and November matchers](actiondict/legacy/), the [five September rule tables](actiondict/legacy/archive/README.md) and [24 recoverable dictionary states](history/README.md). Their publication date records the import. Earlier edits were made outside this repository.

Run `python3 history/snapshot.py` to list the dictionary snapshots. Run `python3 -B -m unittest discover -s tests` to check their structure. Historical contact terms are lexical patterns only. No article text, individual judgments or study datasets are distributed here.

本次导入保留早期规则和可以复原的历史差量。词表相同的版本，识别逻辑仍可能不同。每个版本的可用范围见历史索引。
