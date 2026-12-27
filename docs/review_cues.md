# Optional reader-cue review

Use this after independent full-text coding is locked. It looks for a possible instruction **at a place that both R11-E.2 and R11-E.3.8 may have missed**. A prompt asks the reviewer to inspect the source. It does not change either matcher, create a label, resolve a disputed case or estimate recall.

Run from the repository root with one authorized English text in UTF-8. Keep the source and both outputs local.

```sh
python3 -B tools/review_cues.py < /path/to/your/article.txt
python3 -B tools/review_cues.py --details < /path/to/your/article.txt
```

The default output contains the two version names and counts. The second form also returns private character positions, cue types and rule codes for review. Positions refer to Unicode code points in the supplied string, counting from zero with the upper bound excluded. Preserve line breaks. Empty or unreadable input produces an error. The command uses the standard library, does not call an online service and does not save a copy of the text.

## Why look outside the two outputs?

A comparison cannot detect an omission shared by both versions. [Sumner et al., methods, p. 3](https://kclpure.kcl.ac.uk/ws/files/59003392/bmj.g7015.full.pdf#page=3) distinguished explicit advice directed at the public from advice addressed elsewhere in health reporting. [Golchha et al., pp. 185–186](https://aclanthology.org/2018.icon-1.26.pdf#page=3) examined modal and imperative language in suggestions. Their [error analysis on p. 190](https://aclanthology.org/2018.icon-1.26.pdf#page=8) also shows why such language can flag ordinary narratives. Those studies motivate a second look at audience and wording. The following English patterns, offsets and ordering are project choices. Neither study validates this tool for wildfire coverage.

1. Within the existing sentence boundaries, look for a reader with an option or requirement (`choice`), an appeal to a reader (`request`), an explicit reminder (`direct`) or a prohibition (`avoid`). Skip a defined sequence of introductory words, modifiers and negations. Take the first candidate word. None of these four routes requires a listed action after the cue. The fifth route (`command`) looks for a possible imperative using the inherited action list. The public [code](../tools/review_cues.py) specifies the full patterns. All routes share the original segmentation. Some also use the existing audience vocabulary.
2. Count a candidate word once at the same start and end. Retain all cue types. Shared text means a positive-length intersection. In each matcher, check the recorded verb, action used for access, contact method, main span, object and route target. A positive (A, S, P) or unresolved (U) record that intersects the word in either version goes to `linked`. This is a location check. A wide span can contain a different action.
3. Count every remaining word in `review`. First look for overlap with E.3.8 auxiliary evidence on A, S, P or U, including saved context, linked issues, conditions, purpose and method (`support`). Otherwise check for one of these records starting in the same sentence (`same_sentence`). The remaining group is `separate`. The three groups partition the review prompts. A reviewer may have additional local queues. The tool does not read them.
4. Independently, count prompts associated with any of the [55 priority rules](priority.md) in `with_priority`. The detail view checks the sentence and the existing clause split. It retains a template's route, a missing required context (`co_anchor`), an exclusion (`exclude`) or a returned action–object frame. Multiple rules can point to one candidate. A blocked match stays blocked.

The two accounting checks are `heads = linked + review` and `review = support + same_sentence + separate`. The detail fields `old` and `now` say whether the candidate intersects only other records (`background`) or none of the direct fields (`apart`). A location can matter for one audience and say nothing about another.

## What the reviewer decides

Read the surrounding text. Identify the intended reader, the action or prohibition, any necessary object and the link to the target event. Check for a past event, a quotation, a withdrawn offer or a competing service. Keep an unclear relation open. Record the original independent decision separately from any correction after prompting.

Generic reminders, hypothetical events and non-action verbs can all generate prompts. Service addresses, headings, anaphora and unlisted sentence-initial verbs can escape this check entirely. Even an empty queue leaves the full article in scope. Do not use the queue to select the articles to validate or to fill in the initial human judgments.

## 中文速查

两人先各自全文判读并封存。等需保留的对照完成，作者再用本工具查可能共同遗漏的位置。默认只显示计数和版本。加 `--details` 后，按字符坐标回到未经改动的同一份文本。不要把结果上传。优先核对动作是否具体、谁能做、针对哪场火灾。条件、叙事、机构自己做的事都可能触发。原判、提示后复核和最终合议分开记录。
