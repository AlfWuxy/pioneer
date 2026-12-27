"""公众参与。单靠公益词、机构工作目的或曾经行动，均不构成给读者的选项。"""
import re

from .modern import _r10 as base

GIVE, SERVE, VOICE = "K-PUB1-01", "K-PUB2-01", "K-PUB3-01"
# 行动名与提供选项的语法分开。按整句找发出邀请的位置，不能把连词之后的动词当句首命令。
_START = r"""^\s*(?:[-•*–—“"'‘]\s*|\d+[.)]\s*)*(?:(?:please|also|instead|now)\s+)*"""
_ADDRESSEE = (
    r"\b(?:you|people|readers?|anyone|residents?|neighbors?|community members?|"
    r"volunteers?|donors?|members? of the public|the public|attorneys?|those interested|"
    r"residents who were not directly impacted|those unable to attend (?:the )?community meeting)"
)
_MODAL = (
    r"(?:(?:can|may|should|must|are invited to|are encouraged to|are asked to|are urged to|"
    r"are welcome to|are advised to|are also encouraged to)\s+(?:(?:also|now|still|instead|directly)\s+)*)"
)
_INVITE = (
    r"(?:" + _START + r"|" + _ADDRESSEE + r"\s+" + _MODAL
    + r"|\b(?:asks?|asking|urges?|urging|encourages?|encouraging|invites?|inviting)\s+"
    + _ADDRESSEE + r"\s+to\s+|"
    + r"\b(?:ways? to|here.s how to|here.s how you can|would you like to|here.s where to)\s+)"
)
_NEG = r"(?P<neg>(?:not|never|don.t|do not|avoid|stop|hold off on|refrain from)\s+)?"
_TYPES = (
    (GIVE, r"donate|contribute (?:supplies|food|funds|money)|make (?:a |an? financial |a cash |a monetary |monetary )?donations?|"
           r"schedule (?:a )?blood donation(?: appointment)?|"
           r"give (?:blood|money|cash|funds)|send (?:money|donations?|supplies)|"
           r"bring (?:donations?|clothing|supplies)|drop off (?:donations?|supplies|items)"),
    (SERVE, r"volunteer(?!\s+(?:opportunities|groups|teams|workers|hours|organizations)\b)|"
            r"sign up (?:as a volunteer|to volunteer|to help (?:with|at|clear|clean|deliver|sort))|"
            r"offer (?:a spare room|volunteer hours)|"
            r"foster (?:a |an )?(?:pets?|animals?|dogs?|cats?)|"
            r"check (?:in )?on (?:your |their |older |elderly )*neighbors?"),
    (VOICE, r"testify|(?:submit|provide) (?:a |your |written |public )*comments?|"
            r"(?:give|provide) (?:your |public )?(?:feedback|comments?)|"
            r"share (?:your |their )?(?:feedback|observations)|access (?:the |our |this )?(?:recovery |community )?survey|"
            r"attend (?:an? |the |our )*(?:community meetings?|public hearings?|town halls?)|"
            r"(?:take|fill out|complete|participate in|respond to) (?:an? |the |this |our |community |recovery )*survey"),
)
_ACTS = [(core, re.compile(_INVITE + _NEG + r"(?P<act>" + words + r")\b", re.I))
         for core, words in _TYPES]
# 被动招募、带入口的目的短语与完整名词形式。保留读者的行为和必要条件，不合成新闻示例。
_OTHER = [
    (GIVE, r"\b(?P<act>donations?)\s+(?:(?:are |is )(?:now |still )?"
           r"(?:welcome|accepted|needed|encouraged)|(?:can|may) be (?:made|sent|dropped off))\b"),
    (GIVE, r"\bthe best way to help is to (?P<act>make a (?:monetary |financial )?contribution|donate)\b"),
    (GIVE, _START + r"help (?:people|families|residents|survivors)\b[^.;!?]*\bby "
           r"(?P<act>making a gift|donating|giving (?:blood|money))\b"),
    (SERVE, r"\b(?:(?:currently |still )?(?:seeking|recruiting|looking for)\s+"
            r"(?:more |additional )?(?P<act>volunteers?)\b)"),
    (SERVE, r"\b(?P<act>volunteers?)\s+are (?:now |still |also )?(?:needed|welcome|invited)\b"),
    (SERVE, r"\b(?:those|people|attorneys|individuals) (?:interested in|who want to) "
            r"(?P<act>volunteer(?:ing)?)\b[^.;!?]*?\bcan (?:also )?(?:sign up|register|contact|call|visit)\b"),
    (SERVE, _START + r"to (?P<act>(?P<verb>find) (?P<obj>volunteer opportunities))\b[^,.;!?]*,\s*"
                     r"(?:please )?(?P<route>join|contact|visit|call|go to)\b"
                     r"(?:\s+(?P<portal>(?:https?://)?[\w.-]+\.(?:gov|org|net|com)(?:/[\w/-]*)?))?"),
    (GIVE, _START + r"to (?P<act>donate)\b[^,.;!?]*,\s*(?:please )?"
                    r"(?:visit|go to|call|use|text|send|contact|make)\b"),
    (GIVE, r"\bways to offer (?:volunteer hours|time|goods|supplies)(?:,|\s+or|\s+and)\s*"
           r"(?:small |monetary )?(?P<act>donations?)\b"),
    (SERVE, _START + r"(?P<neg>do not|don.t|never)\s+(?P<act>self[- ]deploy)\b"),
    (GIVE, _START + r"(?P<neg>stop|avoid|refrain from|hold off on)\s+(?P<act>donating|giving|bringing|sending)\b"
                    r"(?=\s+(?:supplies|goods|items|clothing|food|donations|money|to|unsolicited)\b)"),
    (SERVE, _START + r"(?P<act>foster or adopt (?:a |an )?(?:pet|dog|cat))\b"),
    (GIVE, _START + r"(?:visit|call|text|email)\b[^;!?]*?\bto (?P<act>make (?:a |\$[\d,.]+ )*"
           r"donation|donate|give blood)\b"),
    (GIVE, r"\b(?P<act>donations? of (?:food|water|clothing|supplies|money|goods|cash)) "
           r"(?:are|is) (?:now |still )?(?:needed|welcome|requested|being accepted)\b"),
]
_ACTS += [(core, re.compile(rx, re.I)) for core, rx in _OTHER]
_REVIEW = re.compile(
    r"\b(?:whether|might|may not|should have|would have|used to|no longer|not (?:currently |now )?"
    r"(?:seeking|accepting|recruiting|looking for|allowed|invited|asking)|last (?:year|month|week)|"
    r"nobody|formerly|never said|contrary to|rumou?r|false|misleading|scam|not true|"
    r"(?:if|when|unless|until|why) (?:you|they|people|residents?|anyone|the public) (?:can|may|should|must)|"
    r"how many|den(?:y|ies|ied) that|isn.t true|wasn.t|had been|not asking|no need to|"
    r"(?:can|could|will|would|may|might|plans? to|hope to) (?:seek|ask|encourage|urge|invite))\b", re.I)
_PAST = re.compile(
    r"\b(?:attempted to|tried to|decided to|wanted to|planned to|agreed to|promised to|"
    r"volunteered to|used to|went to|signed up to|hoped to|helped to|working to)\s+"
    r"(?:volunteer(?: or | and ))?(?:donate|volunteer|give|help|serve)\b", re.I)


def offers(sentence):
    """返回动员与行为的位置。由共同汇总层合并同一主位置的证据。"""
    for core, pattern in _ACTS:
        for m in pattern.finditer(sentence):
            start, end = m.span("act")
            action = m["act"].lower()
            # 一般活动、能力与预测不能从名词本身推出参与邀请。
            if re.match(r"\s+(?:can|may|has|had|will|was|is|were|said|told|group|efforts?)\b",
                        sentence[end:], re.I) and m.end() == end:
                continue
            # 过去的招募、机构任务、未解问句等保留复核，不直接确认。
            risk = bool(_REVIEW.search(sentence)
                        or (re.search(r"\b(?:seeking|recruiting|looking for)\s+", m[0], re.I)
                            and not re.search(r"\b(?:is|are|we['’]re)\s+(?:currently |still )?$",
                                              sentence[:m.start()], re.I))
                        or re.search(r"\b(?:were|was|had been|previously|stopped|not|isn.t|aren.t)\s*$",
                                     sentence[:m.start()], re.I))
            if core == VOICE and re.search(
                    r"\b(?:site experience|improve your experience|our website|visitor survey|"
                    r"customer satisfaction|household needs survey|personal assistance|case intake)\b", sentence, re.I):
                continue
            if core == VOICE and not re.search(
                    r"\b(?:community|public|recovery|county|council|disaster|rebuilding|"
                    r"town hall|hearing|wildfires?|response|planning|residents|fire|draft)\b", sentence, re.I):
                risk = True
            if re.search(r"\b(?:volunteer|donate|give)\s+(?:fire|firefighters?|staff|manager|"
                         r"coordinator|team|program|efforts?|opportunities|training|workforce)\b", sentence[start:], re.I):
                if re.match(r"^(?:volunteer|donate|give)$", action):
                    risk = True
            result = dict(core=core, start=start, end=end, cue=m.span(),
                          direction="avoid" if m.groupdict().get("neg") else "do", risk=risk,
                          nominal=bool(re.fullmatch(r"donations?|volunteers?", action)))
            if m.groupdict().get("route"):
                result.update(verb=m.span("verb"), obj=m.span("obj"), route_verb=m.span("route"),
                              route_target=m.span("portal") if m["portal"] else None)
            yield result


def invitation_question(sentence, p):
    """只解除面向读者、具体动员问句末尾的问号。其余风险照常检查。"""
    return bool(re.match(r"^\s*would you like to\s+$", sentence[:p["start"]], re.I)
                and re.fullmatch(r"[^?？!]+[?？]", sentence)
                and not re.search(r"\b(?:why|whether|suppose|if|wonder|instead)\b", sentence, re.I))


def unbound(clause, sentence):
    """只在本项没有独立的公众邀请时应用。机构供给仍可另由服务判据处理。"""
    if re.search(r"\bhard of hearing\b", clause, re.I):
        return "X", "hearing_sense"
    if re.search(r"\b(?:no longer|not currently|stopped) accepting donations\b", clause, re.I):
        return "X", "closed_donations"
    if _PAST.search(sentence) and re.search(r"\b(?:volunteer|donate|give|help)\b", clause, re.I):
        return "X", "past_participation"
    if re.search(r"\b(?:volunteers?|donations?)\s+(?:can|may|will|could)\s+"
                 r"(?:cause|impede|interfere|hinder|help|harm|create|overwhelm)\b", clause, re.I):
        return "X", "consequence"
    if re.search(r"\bto help\b", clause, re.I) and not re.search(
        r"\b(?:donat\w*|volunteer\w*|foster\w*|sign up|join|help (?:your |their )?neighbors?|"
        r"pitch in|lend a hand|offer a room|contribute|give blood|help out|help by|"
        r"ways to|how (?:you|to)|want to help|can help|public comment|survey)\b", clause, re.I
    ):
        if re.search(r"\b(?:we are|county|city|the program|officials?|agency|agencies|fema|staff|"
                     r"organization|teams?|government|department)\b", clause, re.I):
            return "B", "provider_purpose"
        return "X", "purpose_only"
    if base.has(base.OFFTOPIC, clause):
        return "X", "offtopic"
    if re.search(r"\b(?:donated|gave|volunteered|raised money|made donations|attended|participated)\b",
                 clause, re.I) and not base.has(base.SIGNAL, clause):
        return "X", "past_participation"
    return "U", "public_link"


def outreach_channel(sentence, clause):
    """按共同用途核对渠道。相同号码可以出现在不同的活动中。"""
    if re.search(r"\b(?:apply|application|receive|assistance|shelter|register for|file a claim|"
                 r"for help|for residents|lost pets?|to report|your case)\b", clause, re.I):
        return False
    if re.match(r"^\s*(?:please )?(?:call|dial|email|visit)\b", clause, re.I):
        if re.search(r"\b(?:to volunteer|volunteer by|sign up to volunteer)\b[^;!?]*?\bor\s+"
                     + re.escape(clause.strip()), sentence, re.I):
            return True
    if re.search(r"\b(?:to find out|to learn) (?:which|where|who)\b.*\baccepting\b.*\bdonations\b",
                 sentence, re.I):
        return bool(re.search(r"\b(?:call|visit|dial)\b", clause, re.I))
    if (re.search(r"\bto (?:make (?:a |\$[\d,.]+ )*donation|donate|give blood)\b", sentence, re.I)
            and re.match(r"^\s*(?:please )?(?:visit|call|text|email|dial)\b", sentence, re.I)
            and not re.search(r"\b(?:apply|application|receive|assistance|register for)\b", sentence, re.I)):
        return bool(re.search(r"\b(?:call|visit|text|email|dial)\b", clause, re.I)
                    and not re.search(r"\b(?:but|instead|while|however|if you need)\b", sentence, re.I))
    if re.search(r"\b(?:volunteer your time|donate to those affected)\b", sentence, re.I):
        return bool(re.fullmatch(r"\s*avoid (?:potential )?scams?\W*", clause, re.I))
    return False
