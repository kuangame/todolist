#!/usr/bin/env python3
"""把一筆「股票資訊」插到 stockinfo/<kind>.json 最前面，然後 git add / commit / push。

用法：
  python3 scripts/add_stockinfo.py --kind gooaye|group --date YYYY-MM-DD \
      --title "EP720" --body-file path.md [--no-push] [--no-git]

  gooaye = 股癌重點 → stockinfo/gooaye.json
  group  = 股票小組每日結論 → stockinfo/group.json

規則：
  - 同 kind + date + title 已存在 → 覆蓋該筆（不重複）；內容完全沒變就不 commit。
  - 筆數依 date 由新到舊排序（同日維持插入順序，新的在前）。
  - body 用簡易 markdown：### 小標、- 條列、1. 編號、| 表格 |、**粗體**、[文字](https://網址)。
  - 公開網站：不要放帳戶金額或個人財務數字。
只用標準函式庫。
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = {"gooaye": "stockinfo/gooaye.json", "group": "stockinfo/group.json"}
LABELS = {"gooaye": "股癌重點", "group": "股票小組每日結論"}


def run(*cmd, check=True):
    r = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
    if check and r.returncode != 0:
        sys.exit("指令失敗：%s\n%s%s" % (" ".join(cmd), r.stdout, r.stderr))
    return r


def main():
    ap = argparse.ArgumentParser(description="新增一筆股票資訊並推上 GitHub")
    ap.add_argument("--kind", required=True, choices=sorted(FILES))
    ap.add_argument("--date", required=True, help="YYYY-MM-DD")
    ap.add_argument("--title", required=True)
    ap.add_argument("--body-file", required=True)
    ap.add_argument("--no-push", action="store_true", help="只 commit，不 push")
    ap.add_argument("--no-git", action="store_true", help="只改 JSON，不做任何 git 動作")
    a = ap.parse_args()

    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.date):
        sys.exit("--date 格式要是 YYYY-MM-DD")
    datetime.date.fromisoformat(a.date)
    with open(a.body_file, encoding="utf-8") as f:
        body = f.read().strip()
    if not body:
        sys.exit("body 是空的")
    title = a.title.strip()

    if not a.no_git:
        run("git", "pull", "--rebase", "--autostash", "-q")

    rel = FILES[a.kind]
    path = os.path.join(REPO, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = {"updated": "", "items": []}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    items = data.get("items", [])

    entry = {"date": a.date, "title": title, "body": body}
    replaced = False
    out = []
    for it in items:
        if it.get("date") == a.date and it.get("title") == title:
            if not replaced:
                out.append(entry)
                replaced = True
            continue  # 同 kind+date+title 只留一筆
        out.append(it)
    if not replaced:
        out.insert(0, entry)
    out.sort(key=lambda x: x["date"], reverse=True)  # stable：同日維持原順序

    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime("%Y-%m-%d")
    new = {"updated": today, "items": out}
    old_items = items
    if out == old_items:
        new["updated"] = data.get("updated", today)  # 內容沒變 → 不動更新日期，也不 commit

    text = json.dumps(new, ensure_ascii=False, indent=2) + "\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("%s：%s 共 %d 筆（%s）" % (rel, "已覆蓋" if replaced else "已新增", len(out), title))

    if a.no_git:
        return
    run("git", "add", rel)
    if run("git", "diff", "--cached", "--quiet", "--", rel, check=False).returncode == 0:
        print("內容沒有變動，不需要 commit")
        return
    verb = "更新" if replaced else "新增"
    msg = "股票資訊：%s%s %s（%s）" % (verb, LABELS[a.kind], title, a.date)
    run("git", "commit", "-q", "-m", msg, "--", rel)
    print("已 commit：" + msg)
    if a.no_push:
        return
    r = run("git", "push", "-q", check=False)
    if r.returncode != 0:  # 遠端有新 commit → 再 rebase 一次重推
        run("git", "pull", "--rebase", "--autostash", "-q")
        run("git", "push", "-q")
    print("已 push：" + run("git", "rev-parse", "--short", "HEAD").stdout.strip())


if __name__ == "__main__":
    main()
