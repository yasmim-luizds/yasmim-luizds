"""Renderiza estatísticas públicas em SVG a partir da API do GitHub."""
import collections
import datetime as dt
import html
import json
import math
import os
from pathlib import Path
import urllib.parse
import urllib.request

USER = os.environ.get("GH_USER", "yasmim-luizds")
TOKEN = os.environ.get("GH_TOKEN", "")
API = "https://api.github.com"


def get(path):
    # Primeiro usa token; tenta consulta pública se a instalação limitar o acesso.
    for token in (TOKEN, "") if TOKEN else ("",):
        headers = {"Accept": "application/vnd.github+json",
                   "User-Agent": "profile-stats",
                   "X-GitHub-Api-Version": "2022-11-28"}
        if token:
            headers["Authorization"] = "Bearer " + token
        try:
            req = urllib.request.Request(API + path, headers=headers)
            with urllib.request.urlopen(req, timeout=12) as response:
                return json.load(response)
        except (OSError, ValueError):
            if not token:
                raise


repos = []
for page in range(1, 11):
    batch = get(f"/users/{USER}/repos?per_page=100&page={page}&type=owner")
    repos.extend(r for r in batch if not r.get("private") and not r.get("fork"))
    if len(batch) < 100:
        break

languages = collections.Counter()
for repo in repos:
    if repo["name"].lower() == USER.lower():
        continue
    languages.update(get("/repos/" + repo["full_name"] + "/languages"))

total = sum(languages.values())
top = languages.most_common(5)
since = (dt.date.today() - dt.timedelta(days=365)).isoformat()


def count(path, query):
    try:
        data = get(path + "?" + urllib.parse.urlencode({"q": query, "per_page": 1}))
        if data.get("incomplete_results"):
            return "—"
        return str(data["total_count"])
    except (OSError, ValueError, KeyError):
        return "—"


commits = count("/search/commits", f"author:{USER} author-date:>={since} is:public")
prs = count("/search/issues", f"author:{USER} type:pr created:>={since} is:public")
stars = sum(r.get("stargazers_count", 0) for r in repos)
colors = ["#C2B1DF", "#E9A6B6", "#9CBBAA", "#D9BE92", "#93ACCC"]
esc = html.escape
parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="880" height="300" viewBox="0 0 880 300" role="img">',
         '<title>Estatísticas públicas do GitHub</title>',
         '<style>text{font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Arial,sans-serif}.title{fill:#E9A6B6;font-weight:600}.fg{fill:#E6EDF3}.muted{fill:#9da7b3}.panel{fill:#161b22;stroke:#30363d}.grid{stroke:#434b56;fill:none}@media(prefers-color-scheme:light){.title{fill:#a24765}.fg{fill:#24292f}.muted{fill:#57606a}.panel{fill:#f6f8fa;stroke:#d0d7de}.grid{stroke:#b6bec8}}</style>',
         '<rect x=".5" y=".5" width="426" height="299" rx="6" class="panel"/>',
         '<rect x="444" y=".5" width="435" height="299" rx="6" class="panel"/>']


def txt(x, y, value, cls="fg", size=14, anchor="start"):
    parts.append(f'<text x="{x}" y="{y}" class="{cls}" font-size="{size}" text-anchor="{anchor}">{esc(str(value))}</text>')


txt(15, 27, "Radar de linguagens", "title", 17)
txt(460, 27, "Atividade e linguagens", "title", 17)
if len(top) >= 3:
    cx, cy, radius = 214, 145, 83
    n = len(top)
    def point(i, r):
        a = 2 * math.pi * i / n - math.pi / 2
        return cx + r * math.cos(a), cy + r * math.sin(a)
    def poly(points):
        return " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    for scale in (.25, .5, .75, 1):
        parts.append(f'<polygon points="{poly(point(i, radius*scale) for i in range(n))}" class="grid"/>')
    for i, (name, value) in enumerate(top):
        x, y = point(i, radius)
        parts.append(f'<path d="M{cx} {cy}L{x:.1f} {y:.1f}" class="grid"/>')
        x, y = point(i, radius + 24)
        txt(round(x, 1), round(y + 5, 1), name, "fg", 13, "middle")
    vals = [point(i, radius * math.sqrt(v / top[0][1])) for i, (_, v) in enumerate(top)]
    parts.append(f'<polygon points="{poly(vals)}" fill="#C2B1DF" fill-opacity=".24" stroke="#C2B1DF" stroke-width="2"/>')
    for x, y in vals:
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#C2B1DF"/>')
else:
    txt(214, 144, "Dados insuficientes para o radar", "muted", 14, "middle")
txt(214, 278, "Volume de código • escala raiz quadrada", "muted", 12, "middle")

txt(460, 53, "Commits públicos (12 meses)")
txt(862, 53, commits, "fg", 14, "end")
txt(460, 73, "Pull requests públicos (12 meses)")
txt(862, 73, prs, "fg", 14, "end")
txt(460, 93, "Repositórios públicos próprios")
txt(862, 93, len(repos), "fg", 14, "end")
txt(460, 113, "Estrelas recebidas")
txt(862, 113, stars, "fg", 14, "end")
txt(460, 138, "Principais linguagens", "title", 14)
for i, (name, value) in enumerate(top):
    pct = 100 * value / total if total else 0
    y = 158 + i * 22
    parts.append(f'<circle cx="465" cy="{y-4}" r="4" fill="{colors[i]}"/>')
    txt(476, y, name, "fg", 12)
    parts.append(f'<rect x="610" y="{y-10}" width="173" height="7" rx="3" fill="#30363d"/>')
    parts.append(f'<rect x="610" y="{y-10}" width="{173*pct/100:.2f}" height="7" rx="3" fill="{colors[i]}"/>')
    txt(862, y, f"{pct:.1f}%", "fg", 12, "end")
txt(460, 282, "Atualizado em " + dt.date.today().strftime("%d/%m/%Y") + " • — = indisponível", "muted", 11)
parts.append("</svg>")
Path("assets/stats.svg").write_text("".join(parts), encoding="utf-8")
