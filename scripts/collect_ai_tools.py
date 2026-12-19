#!/usr/bin/env python3
"""Collect AI product and tool announcements from publisher-owned RSS feeds."""
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse
import json, re, xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=ROOT/"ai-tools.json"
UA="FeatureFlow-AIToolsExplorer/1.0"
MAX_AGE_DAYS=180
SOURCES=[
 {"company":"OpenAI","url":"https://openai.com/news/rss.xml","domains":{"openai.com"}},
 {"company":"Google","url":"https://blog.google/technology/ai/rss/","domains":{"blog.google"}},
 {"company":"Anthropic","url":"https://www.anthropic.com/news/rss.xml","domains":{"anthropic.com"}},
 {"company":"Google DeepMind","url":"https://deepmind.google/blog/rss.xml","domains":{"deepmind.google"}},
 {"company":"Meta","url":"https://about.fb.com/news/feed/","domains":{"about.fb.com"}},
 {"company":"Microsoft","url":"https://blogs.microsoft.com/feed/","domains":{"blogs.microsoft.com"}},
 {"company":"Adobe","url":"https://blog.adobe.com/en/topics/firefly/feed","domains":{"blog.adobe.com"}},
 {"company":"Mistral AI","url":"https://mistral.ai/news/rss","domains":{"mistral.ai"}},
 {"company":"Hugging Face","url":"https://huggingface.co/blog/feed.xml","domains":{"huggingface.co"}},
 {"company":"NVIDIA","url":"https://blogs.nvidia.com/feed/","domains":{"blogs.nvidia.com"}},
 {"company":"AWS","url":"https://aws.amazon.com/blogs/machine-learning/feed/","domains":{"aws.amazon.com"}},
 {"company":"Perplexity","url":"https://www.perplexity.ai/hub/blog/rss.xml","domains":{"perplexity.ai"}},
]
LAUNCH=re.compile(r"\b(introduc|launch|announc|available|release|preview|roll.?out|new model|new tool|now in|general availability|open source|open.?weight|agent)\b",re.I)
AI=re.compile(r"\b(ai|artificial intelligence|agent|model|llm|generative|copilot|assistant|video generation|image generation|voice|reasoning|multimodal|robot)\b",re.I)
NOISE=re.compile(r"\b(customer stor(y|ies)|case stud(y|ies)|webinar|event recap|earnings|quarterly results|job opening|research paper)\b",re.I)
def clean(s):
 s=unescape(s or "")
 s=re.sub(r"<(?:script|style).*?>.*?</(?:script|style)>"," ",s,flags=re.I|re.S)
 return re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",s)).strip()[:1000]
def txt(node,names):
 for c in node:
  tag=c.tag.rsplit("}",1)[-1].lower()
  if tag in names:
   if tag=="link":
    return c.attrib.get("href") or (c.text or "").strip()
   return "".join(c.itertext()).strip()
 return ""
def parse_date(s):
 try:
  d=datetime.fromisoformat(s.replace("Z","+00:00"))
 except Exception:
  try:d=parsedate_to_datetime(s)
  except Exception:return ""
 if d.tzinfo is None:d=d.replace(tzinfo=timezone.utc)
 return d.astimezone(timezone.utc).date().isoformat()
def main():
 by={}
 errors=[]
 for source in SOURCES:
  try:
   req=Request(source["url"],headers={"User-Agent":UA,"Accept":"application/rss+xml, application/atom+xml, application/xml, text/xml"})
   with urlopen(req,timeout=20) as r: root=ET.fromstring(r.read(3500000))
   nodes=[n for n in root.iter() if n.tag.rsplit("}",1)[-1].lower() in {"item","entry"}]
   for n in nodes[:35]:
    title=clean(txt(n,{"title"})); link=txt(n,{"link"})
    if not link:
     link=txt(n,{"guid","id"})
    host=(urlparse(link).hostname or "").lower()
    if not title or not link or not any(host==d or host.endswith("."+d) for d in source["domains"]):continue
    desc=clean(txt(n,{"description","summary","content","encoded"}))
    date=parse_date(txt(n,{"pubdate","published","updated","date"}))
    if date and datetime.fromisoformat(date).date() < (datetime.now(timezone.utc)-timedelta(days=MAX_AGE_DAYS)).date():continue
    blob=title+" "+desc
    if not LAUNCH.search(title) or not AI.search(blob) or NOISE.search(title):continue
    if re.search(r"\\b(customer|customers|case study|case studies|partner|partners|researchers|benchmark)\\b", title, re.I): continue
    key=(source["company"].lower(),title.lower(),date)
    by[key]={"id":str(abs(hash(key))),"title":title,"company":source["company"],"date":date,"summary":desc or "Open the official announcement for the product description.","category":"AI product / capability","source":link,"source_type":"Official company announcement","status":"Needs review"}
  except Exception as e: errors.append(source["company"]+": "+type(e).__name__)
 items=sorted(by.values(),key=lambda x:x.get("date",""),reverse=True)[:180]
 OUTPUT.write_text(json.dumps({"lastUpdated":datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z"),"sourcesChecked":len(SOURCES)-len(errors),"sourceErrors":errors,"note":"Items are collected from company-owned feeds. Each item links to its original publisher. This feed is a discovery shortlist, not a guarantee that every item is a consumer-ready tool; review the announcement before relying on availability or pricing.","tools":items},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
 print(f"Checked {len(SOURCES)-len(errors)}/{len(SOURCES)} company feeds; found {len(items)} AI launch candidates; errors {len(errors)}")
if __name__=="__main__":main()
