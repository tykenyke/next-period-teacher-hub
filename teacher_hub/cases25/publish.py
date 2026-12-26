"""사례별 나이스 근거, 실제 실행 결과, 교사 해설을 하나로 묶어 오프라인 문서와 앱 자료를 만든다."""
from datetime import date
from html import escape
import json

from replay import BASE, TITLES, load, run_all, require, digest
from school import dayname, roomname
from services import period

WEB=BASE.parent/"web"
SOURCE="https://open.neis.go.kr/portal/data/service/selectServicePage.do?infId=OPEN"
LINKS={
    "학교기본정보":SOURCE+"17020190531110010104913&infSeq=2",
    "학급정보":SOURCE+"15320190408174919197546&infSeq=1&page=1&rows=10",
    "중학교시간표":SOURCE+"15120190408165334348844&infSeq=2&page=1&rows=10",
    "학사일정":SOURCE+"17220190722175038389180&infSeq=2",
}
NOTES={
 "plan":"NEIS 학급과 시간표를 비교했다. 교과 목표와 필요한 차시 수는 시연용으로 정했다. 실제 학교의 이수 진도는 알 수 없다.",
 "concept":"TIMSS 2011 8학년 공개 예시 답안 2건을 한국어 또는 수식으로 정리했다. 답안과 정답률은 이 학교의 자료가 아니다. 진단일은 시연용으로 골랐다.",
 "memo":"공개 안내에서 교사가 처리할 부분만 요약했다. 학교·기관의 마감과 앱이 제안한 사전 확인 날짜를 구분한다.",
 "notice":"통신문 또는 운영계획을 발췌·정리한 입력이다. 같은 날의 일정과 과목은 확인 단서이며 실제 운영이나 최종 배포 여부를 뜻하지 않는다.",
 "week":"나이스의 대상 학년과 해당 반의 교시를 사용했다. 짧은 안내 예문은 편집본이며 실제 발송되지 않았다."
}
INTRO="2026년 NEIS 학교 자료와 공개 문서로 재구성한 시연 사례다. 해당 학교의 실제 앱 사용, 학생 성취도 또는 교사 업무 수행을 조사한 결과가 아니다."
METH="교육청 코드 기준으로 광주(F10)와 전남(Q10)을 구분했다. 17개 지역에서 한두 학교씩 골랐고, 기능별로 지역과 학교가 모두 다르다. 시연 목적의 선별 사례로 전국 빈도나 효과를 추정할 수 없다."
HOW="학교·학년·기간별 원본 시간표에서 형식이 불완전한 행을 빼고 같은 날짜·반·교시를 한 번만 센다. 시험·수련·휴업 등 수업 변경 가능성이 높은 교시는 보류한다. 학사일정 미등록을 취소나 오류로 판단하지 않는다."
def md(datepart):
    return dayname("2026-"+datepart)


def inp(t):
    if t["service"]=="plan":
        return f'{t["subject"]} · 목표 {t["required"]}차시\n'+t["topic"]
    if t["service"]=="concept":
        return t["topic"]+"\n"+"\n".join(f"응답 {i}  {v}" for i,v in enumerate(t["text"].splitlines(),1))
    if t["service"]=="week":
        return f'{t["grade"]}학년 {t["room"]}반 · {t["anchor"]}부터 7일간 · 담임 메모 없음'
    return t["text"]


def enrich(c,d,r,m,tests,raw):
    t=c["task"]
    name=t["service"]
    tag=c["id"]
    z=t["grade"]
    school=d["school"]
    label=f"{z}학년 "+(f'전체 {len(d["classes"])}개 반' if name=="plan" else roomname(t["room"]))
    if "subject" in t:
        label+=" · "+t["subject"]
    own=[x for x in d["lessons"] if x["room"]==t["room"]]
    tasks=[x for x in d["events"] if x["title"]!="토요휴업일"]
    bylabel={x["label"]:x["items"] for x in r["sections"]}
    result=m["response"]
    counts=d["sources"]
    actual=len(d["lessons"])
    clean=counts["misTimetable"]["invalid"]
    merged=counts["misTimetable"]["rows"]-actual-clean
    evidence=[]
    mini=[]
    if name=="plan":
        ns=c["expected"]
        low,high=min(ns),max(ns)
        head=f"공통 {low}차시 · 반별 {low}~{high}차시 · 최대 {high-low}차시 차이"
        for x in bylabel["반별 수업 후보"]:
            evidence.append([x["label"],x["tag"],x["body"]+(f' · 별도 보류 {x["held"]}교시' if x["held"] else "")])
        mini=[["반별 후보", "   ".join(f"{i}반 {n}" for i,n in enumerate(ns,1))],
              ["공통 계획", f'목표 {t["required"]}차시 중 {low}차시 공통 진행 · 최소 {t["required"]-low}차시 조정 검토']]
        caption="교시 수는 보류를 뺀 후보이며 실제 이수 여부는 교사가 확인한다."
        ai="① "+result["core"][0]+"\n② "+result["extension"]
    elif name=="concept":
        slots=bylabel["후속 수업 후보"]
        head="재설명 "+slots[0]["tag"]+" → 재확인 "+slots[1]["tag"]
        diagnostic=next(x for x in own if x["day"]==t["anchor"] and x["subject"]==t["subject"])
        mini=[["진단 가정",period(diagnostic)]]+[[x["label"],x["tag"]] for x in slots]
        evidence=[["진단일로 선택",period(diagnostic),t["subject"]+" · 시간표에서 선택"]]+[
            [x["label"],x["tag"],x["body"]] for x in slots]
        caption=f'TIMSS 2011 문항 {c["item"]} · 당시 한국 정답률 {c["kr"]}% · 국제 평균 {c["international"]}% · 이 학교 성취도와 무관'
        ai=" / ".join(f'응답 {j["number"]} {j["verdict"]}' for j in sorted(result["judgements"], key=lambda j:j["number"]))+"\n"+result["reteach"]
    elif name=="memo":
        due,a,b=c["expected"]
        head=c["deadline"]+" · 안내 "+md(a)+" → 확인 "+md(b)
        mini=[["사전 안내",md(a)],["누락 확인",md(b)],["공식 기한",c["deadline"]]]
        for label2,day in [("안내 후보",a),("확인 후보",b),("공지 마감",due)]:
            cols=[x for x in own if x["day"]=="2026-"+day and not x["hold"]]
            evidence.append([label2,md(day)," · ".join(str(x["period"])+"교시 "+x["subject"] for x in cols) or "수업 후보 없음 · 공식 접수 경로 확인"])
        caption="희망자에게 적용한다. 기준일을 직접 지정하지 않고 공지 요약에서 마감일을 추출했다."
        ai="\n".join(str(i)+". "+text for i,text in enumerate(result["todo"],1))
    elif name=="notice":
        head=c["headline"]
        entries=bylabel["날짜별 대조 결과"]
        evidence=[[x["label"],x["tag"],x["body"]] for x in entries]
        mini=r["stats"]
        caption=c["normalize"]
        ai=" · ".join(f'{i+1}번 {x["role"]}' for i,x in enumerate(result["mentions"]))
        if tag=="N04":
            ai+="\n앱은 두 제목의 표기가 달라 원문 확인으로 표시했다. 교사 대조에서는 날짜와 두 과목을 따로 확인했다."
    else:
        head=c["short"]
        a,b,h=c["expected"]
        mini=[["시간표 확인",f"{a}일"],["타 학년 제외",f"{b}건"],["평일 교시 보류",f"{h}개"]]
        evidence=[[x["label"],x["tag"] or "조회",x["body"]] for x in bylabel["요일별 근거"]]
        caption="안내 대상은 날짜별로 학년 정보가 일치하는 행사다. 토요휴업은 평일 보류 교시 수에서 제외했다."
        ai=c["blurb"]
    extra=""
    if merged:
        extra+=f"동일한 날짜·반·교시 {merged}행을 통합했다. "
    if clean:
        extra+=f"과목명이 비어 있던 {clean}행은 제외했다. "
    if tag=="M04":
        extra+="10/28~29 ‘3학년 정기고사’의 대상값이 세 학년 모두로 들어 있어 앱이 보류했다. 10/30과 11/2 후보에는 영향이 없다."
    if tag=="N04":
        extra+="11/24~27의 날짜 4개와 시험표 양 끝의 두 과목은 별도 검증 코드로 확인했다."
    inputs=inp(t)
    return dict(**c,school=school,label=label,serviceName=TITLES[name],summary=head,description=NOTES[name],
                caption=caption,mini=mini,inputText=inputs,excerpt=ai,table=evidence,events=tasks,
                sources=counts,identity=raw["identity"],fetched=d["fetched"],slots=actual,merged=merged,
                invalid=clean,extra=extra.strip(),model=m["engine"],generated=m["time"],checks=tests,
                sourceDigest=digest(raw),output=r)


def jsn(data,indent=None):
    return json.dumps(data,indent=indent,ensure_ascii=False)


def tabline(t):
    return t.replace("|","｜").replace("\n"," ")


def source_note(x):
    timetable={"elementary":"elsTimetable","middle":"misTimetable","high":"hisTimetable"}[x["task"].get("level","middle")]
    return f'NEIS {x["school"]["id"]} · {x["task"]["start"]} ~ {x["task"]["end"]} · 학급 {x["sources"]["classInfo"]["rows"]}행 · 일정 {x["sources"]["SchoolSchedule"]["rows"]}행 · 시간표 {x["sources"][timetable]["rows"]:,}행 → {x["slots"]:,}교시'


def markdown(data):
    cases=data["cases"]
    text=["# 다음 교시 | 중학교 교사 업무 사례 25선","",INTRO,"",METH,"",HOW,"",data["summary"],"",
          " · ".join("["+label+"]("+url+")" for label,url in LINKS.items()),"",
          "오개념 재수업의 공개 답안과 정답률은 IEA TIMSS 2011 8학년 자료를 썼다. 학교별 진단 사례는 수업을 가정해 재구성했다.",
          "","|번호|기능|지역·학교|핵심 결과|","|---|---|---|---|"]
    for x in cases:
        s=x["school"]
        text.append(f'|{x["id"]}|{x["serviceName"]}|{s["region"]} {s["name"]}|{tabline(x["summary"])}|')
    for x in cases:
        s=x["school"]
        text.extend(["","---","",f'## {x["id"]} · {x["title"]}',"",
            f'**{s["region"]} {s["name"]} · {x["label"]} · {x["serviceName"]}**',"",x["description"],
            "",source_note(x),"","### 시연 입력","",x["inputText"].replace("\n","  \n"),
            "","### 대조 결과","",x["summary"],"",x["signal"],"",x["caption"],"",
            " | ".join(f'**{k}** {v}' for k,v in x["mini"]),"","### 교사 활용","",x["action"],"",x["check"],"",
            "### "+("보호자용 편집 예문" if x["task"]["service"]=="week" else "앱의 AI 초안 발췌"),"",
            x["excerpt"].replace("\n","  \n"),""])
        if x["extra"]:
            text.extend([x["extra"],""])
        if x["source"]:
            text.extend([" · ".join("["+title+"]("+url+")" if url else title for title,url in x["source"]),""])
        text.extend(["세부 검사     "+" · ".join(x["checks"]),""])
    (BASE/"cases.md").write_text("\n".join(text),encoding="utf-8")


def h(x):
    return escape(str(x),quote=True)


def link(label,href):
    return (f'<a href="{h(href)}" target="_blank" rel="noopener noreferrer">{h(label)} ↗</a>' if href else h(label))


def facts(rows):
    return "".join(f'<div><dt>{h(k)}</dt><dd>{h(v)}</dd></div>' for k,v in rows)


def table(cols,rows):
    return ('<div class="tbl"><table><thead><tr>'+"".join(f'<th scope="col">{h(t)}</th>' for t in cols)+
            '</tr></thead><tbody>'+"".join('<tr>'+"".join('<td>'+h(a)+'</td>' for a in line)+'</tr>' for line in rows)+'</tbody></table></div>')


def display(c,pos):
    s=c["school"]
    task=c["task"]
    cat=task["service"]
    num=c["id"]
    inputlabel={"worksheet":"학습지 설정","plan":"교사가 설정한 학습 목표","concept":"공개 문항과 답안 요약","memo":"마감 추출용 입력","notice":"검사에 쓴 문장","week":"안내문 범위"}[cat]
    summarylabel={"worksheet":"학습지 검토","plan":"AI가 제안한 첫 차시와 추가 연습","concept":"AI 분류와 재설명","memo":"AI가 뽑은 확인 목록","notice":"AI가 구분한 날짜의 역할","week":"보호자용으로 편집한 예문"}[cat]
    cols={"worksheet":["번호","난이도","문항"],"plan":["학급","차시","공개 교시"],"concept":["구분","날짜","근거"],"memo":["구분","날짜","당일 시간표"],
          "notice":["날짜와 역할","판정","대조한 자료"],"week":["날짜","상태","학급 안내 근거"]}[cat]
    level=task.get("level","middle")
    school_type={"elementary":"초등학교", "high":"고등학교", "middle":"중학교"}[level]
    query=f"level={level}&amp;" if level!="middle" else ""
    if level!="middle":
        summarylabel="수업과 학급 운영에 적용하기"
        if cat=="concept":inputlabel="시연용 문항과 가상 응답"
    human=f'{s["region"]} {s["name"]}'
    extraevents=[[dayname(e["day"]),e["title"],"·".join(map(str,e["grades"]))+"학년" if e["grades"] else "미정",
                  {"yes":"해당","no":"타 학년","unknown":"확인"}[e["applies"]]] for e in c["events"]]
    references=" · ".join(link(*v) for v in c["source"])
    addendum=f'<div class="quality">{h(c["extra"])}</div>' if c["extra"] else ""
    line=f'<p class="sources">{references}</p>' if references else ""
    raw=c["output"]
    checklist="".join("<li>"+h(t)+"</li>" for t in c["checks"])
    separate=('<h4>활동지 · 교사용 풀이 제외</h4>' if cat=="concept" else '<h4>앱에서 작성한 주간 안내 초안</h4>')
    sheet=('<div class="copyhead">'+separate+f'<button data-copy="letter-{num}">초안 복사</button></div><pre id="letter-{num}">'+h(raw["letter"])+"</pre>") if raw["letter"] else ""
    timing=c["fetched"][:19].replace("T"," ")
    title=f'<span>{num}</span> {h(c["serviceName"])}'
    factsclass="plan" if cat=="plan" else "three"
    detail=""
    if cat=="week":
        days=[]
        for i, (dt,status,body) in enumerate(c["table"][:5]):
            event_list=[e["title"] for e in c["events"] if dayname(e["day"])==dt and e["applies"]=="yes"]
            desc=" · ".join(event_list) if event_list else "시간표 수록"
            days.append(f'<div><b>{h(dt)}</b><span>{h(desc)}</span></div>')
        detail='<div class="days">'+"".join(days)+'</div>'
    events=(table(["날짜","행사명","대상","현재 학년"],extraevents) if extraevents else '<p>토요휴업일을 제외하면 조회 기간에 등록된 행사가 없습니다.</p>')
    return f"""
<article id="case-{num}" data-kind="{cat}" data-region="{h(s['region'])}" class="sheet {cat}">
 <div class="casebar"><b>{title}</b><span class="casepage">다음 교시　/　{pos:02d} of 25</span></div>
 <div class="inner">
  <div class="metaline"><strong>{h(human)}</strong> <span>{h(c['label'])}</span> <time>{task['start'].replace('-','.')} – {task['end'][5:].replace('-','.')}</time></div>
  <h2 tabindex="-1">{h(c["title"])}</h2>
  <p class="answer">{h(c["summary"])}</p>
  <dl class="counts {factsclass}">{facts(c['mini'])}</dl>
  <div class="piece indata"><div class="copyhead"><h3>{inputlabel}</h3><button data-copy="data-{num}">입력 복사</button></div><p id="data-{num}">{h(c["inputText"])}</p>{detail}</div>
  <div class="piece"><h3>자료에서 확인한 내용</h3><p>{h(c["signal"])}</p><p class="sub">{h(c["caption"])}</p></div>
  <div class="piece"><h3>교사가 할 일</h3><p>{h(c["action"])}</p></div>
  <div class="suggestion"><h3>{summarylabel}</h3><p>{h(c["excerpt"])}</p></div>
  <div class="piece caution"><h3>확인할 점</h3><p>{h(c["check"])}</p></div>
  <div class="sourcebox">
   <p>{h(c['description'])}</p>
   <p>{h(source_note(c))}</p>
   {line}
  </div>
  <div class="printbar"><span>다음 교시　·　2026 {school_type} 교사 업무 사례집</span><strong>{num}　 /　 {pos+1:02d}</strong></div>
  <div class="onlineextras">
   <div class="acts">
    <a class="run" href="/?{query}case={num}" target="_blank" rel="noopener">이 사례로 앱 열기 ↗</a>
    <button data-copy="result-{num}">앱 결과 복사</button><button data-print="one">이 사례 인쇄</button>
   </div>
   <details class="expand"><summary>나이스 대조 근거 및 확인 항목</summary>
    <div class="more"><h4>학급 자료</h4>{table(cols,c["table"])}{addendum}
    <h4>공개 학사일정 · 토요휴업일 제외</h4>{events}
    <h4>다시 실행하여 맞춰 본 항목</h4><ul class="checked">{checklist}</ul>
    <p class="sub">NEIS 조회 시각 {timing} KST · 교육청 {h(s["office"])} · 학교 {h(s["code"])} · 학년 {task["grade"]}</p></div>
   </details>
   <details class="expand"><summary>앱의 전체 실행 결과{(" 및 학생용 활동지" if cat=="concept" and raw["letter"] else "")}</summary>
    <div class="more"><p class="sub">{"앱 계산" if level!="middle" else "LangChain"} · {h(c["model"])} · {h(c["generated"][:16].replace("T"," "))} KST 저장본</p>
    <pre id="result-{num}">{h(raw["plain"])}</pre>{sheet}</div>
   </details>
   <div class="switcher"><button data-delta="-1">← 이전 사례</button><span>{pos} / 25</span><button data-delta="1">다음 사례 →</button></div>
  </div>
 </div>
</article>"""


def page(data,online):
    cases=data["cases"]
    nav=[]
    cover=[]
    groups=[]
    for n,(kind,name) in enumerate(data.get("titles",TITLES).items(),1):
        group=[]
        coverblock=[]
        for c in cases:
            if c["task"]["service"]!=kind:
                continue
            num=c["id"]
            s=c["school"]
            home=h(s["region"]+" "+s["name"])
            keywords=" ".join([c["title"],c["summary"],c["signal"],c["inputText"],c["label"],name])
            group.append(f'<a href="#{num}" data-id="{num}" data-region="{h(s["region"])}" data-keywords="{h(keywords)}"><span>{num}</span><div><strong>{home}</strong><small>{h(c["title"])}</small></div></a>')
            coverblock.append(f'<a href="#case-{num}"><small>{num}</small><b>{home}</b><span>{h(c["title"])}</span></a>')
        groups.append(f'<button data-filter="{kind}" aria-pressed="false">{name}</button>')
        nav.append(f'<section data-group="{kind}"><h3>0{n}　{name}</h3>{"".join(group)}</section>')
        cover.append(f'<section><h3>{name}</h3>{"".join(coverblock)}</section>')
    locs=list(dict.fromkeys(x["school"]["region"] for x in cases))
    options="".join(f'<option>{h(val)}</option>' for val in sorted(locs))
    stories="".join(display(v,i) for i,v in enumerate(cases,1))
    school_type=data.get("school_type","중학교")
    year,month,day=data.get("collected","2026-12-19").split("-")
    methods=" · ".join(link(k,v) for k,v in data.get("sources",LINKS).items())
    intro,method=data.get("note",INTRO),data.get("regionMethod",METH)
    guidance=data.get("guidance","실행 결과는 저장된 초안입니다. 공개 문서의 해당 부분을 요약하고, 날짜와 교시를 풀어 썼습니다. 재수업 5건은 TIMSS 2011 8학년 공개 문항의 예시 답안과 국내 학교의 시간표를 조합했습니다. 해당 학교 학생의 답안이나 성적은 수집하지 않았습니다.")
    guide=f'<p>{h(intro)}</p><p>{h(method)}</p><p>{HOW}</p><p>{h(data["summary"])}</p><p>{methods}</p>'
    style=(BASE/"style.css").read_text(encoding="utf-8")
    script=(BASE/"reader.js").read_text(encoding="utf-8")
    if online:
        style=style.replace("../web/PretendardVariable.woff2","PretendardVariable.woff2")
        script='<script defer src="cases25.js"></script>'
    else:
        script='<script>'+script+'</script>'
    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>다음 교시 · 전국 {school_type} 25개교 사례집</title>
<style>{style}</style></head>
<body>
<div class="cover">
  <div class="flag">다음 교시　 /　 2026 교사 업무 사례집 <span>NEIS　×　LangChain</span></div>
  <h1>전국 {school_type} 25개교의 수업과 학급 운영</h1>
  <p class="introlead">17개 지역에서 고른 학교 자료를 다섯 가지 교사 업무에 적용했습니다. 각 사례는 다음 쪽부터 한 장씩 읽을 수 있습니다.</p>
  <div class="toc">{"".join(cover)}</div>
  <div class="method">{guide}</div>
  <div class="printbar"><span>{year}.{month}.{day} 수집　·　교육청 코드 기준</span><b>목차　 /　 01</b></div>
</div>
<header class="hero">
 <div class="wrap">
  <div class="brandline"><span class="brand">다음 교시 <em>교사 업무 사례집</em></span><div class="hero-actions"><button id="guide">자료와 검증 방법</button><button data-print="all">전체 인쇄</button></div></div>
  <h1>전국 {school_type} 25개교의 수업과 학급 운영</h1>
  <p>17개 지역 · 기능별 5건 · {year}년 {month}월 {day}일 수집</p>
 </div>
</header>
<main class="wrap">
 <section id="methods" hidden><h2>자료와 검증 방법</h2>{guide}
  <p>{h(guidance)}</p>
  <p>세부 검사 수는 각 기능의 기대값을 대조한 수입니다. 학교 효과나 정확도에 대한 통계는 아닙니다. 화면에서는 학교명을 눌러 이동하고, 하단에서 나이스 근거와 실제 앱 출력을 펼칠 수 있습니다. 전체 인쇄 시 표지와 요약 25쪽이 나옵니다.</p>
 </section>
 <nav aria-label="업무별 사례" class="tabs"><button data-filter="all" aria-pressed="true">전체 25</button>{"".join(groups)}</nav>
 <div class="workspace">
  <aside>
   <div class="tools"><div class="search"><input id="q" type="search" placeholder="학교, 과목, 행사 검색" aria-label="사례 검색"><select id="region" aria-label="지역 선택"><option value="">전국</option>{options}</select></div>
   <div class="filterline"><span id="matches" role="status">25개 사례</span><button id="clear">전체 보기</button></div>
   <select id="pick" aria-label="사례 선택"></select></div>
   <div id="links">{"".join(nav)}</div>
  </aside>
  <div id="stories"><section id="nothing" hidden><h2>조건에 맞는 사례가 없습니다.</h2><button id="restart">전체 사례로 돌아가기</button></section>{stories}</div>
 </div>
 <footer>나이스 교육정보 개방 포털 · 교사 검토용 시연 자료 · 학교별 실제 운영은 최종 공지를 확인하세요.</footer>
</main>
<div id="msg" role="status" hidden></div>{script}
</body></html>"""


def publish():
    saved=load()[1]
    xs=[enrich(*result,saved[result[0]["id"]]) for result in run_all()]
    raw={k:sum(c["sources"][k]["rows"] for c in xs) for k in xs[0]["sources"]}
    total=sum(c["slots"] for c in xs)
    removed=sum(c["invalid"] for c in xs)
    merged=sum(c["merged"] for c in xs)
    n=sum(len(c["checks"]) for c in xs)
    require(total+removed+merged==raw["misTimetable"],"전체 행 수 검증")
    data=dict(title="다음 교시 · 전국 중학교 25개교",date="2026-12-19",note=INTRO,regionMethod=METH,calculation=HOW,
              schools=len(xs),regions=len({x["school"]["office"] for x in xs}),checks=n,apiRows=raw,uniqueSlots=total,
              sources=LINKS, summary=(f'학급 {raw["classInfo"]:,}행, 학사일정 {raw["SchoolSchedule"]:,}행, 시간표 {raw["misTimetable"]:,}행을 조회했다. '
              f'미기재 {removed}행과 중복 {merged}행을 뺀 교시는 {total:,}개다. LangChain과 GPT로 {len(xs)}건을 실행하고 저장본에서 세부 검사 {n}개를 통과했다.'), cases=xs)
    print(data["summary"])
    (BASE/"cases.json").write_text(jsn(data,2),encoding="utf8")
    markdown(data)
    schoolform={x["id"]:{k:v for k,v in x["task"].items() if k!="ai"} for x in xs}
    (WEB/"case-presets.json").write_text(jsn(schoolform),encoding="utf8")
    # 학교급별 앱 연결을 처리하는 web/cases25.js는 오프라인 reader.js와 별도로 유지한다.
    (WEB/"cases25.html").write_text(page(data,True),encoding="utf8")
    (BASE/"index.html").write_text(page(data,False),encoding="utf8")


if __name__=="__main__":
    publish()
