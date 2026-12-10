"""Build self-hosted GitHub stats + top-language SVG cards (dark & light) from the GraphQL API."""
import json, os, sys, urllib.request
from xml.sax.saxutils import escape as esc

USER, OUT = sys.argv[1], sys.argv[2]
Q = """query($login:String!){user(login:$login){
 followers{totalCount} pullRequests{totalCount} issues{totalCount}
 repositoriesContributedTo(contributionTypes:[COMMIT,PULL_REQUEST,ISSUE]){totalCount}
 contributionsCollection{totalCommitContributions restrictedContributionsCount}
 repositories(ownerAffiliations:OWNER,isFork:false,first:100){totalCount nodes{stargazerCount
  languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}}}"""

def fetch():
    if os.environ.get("STATS_FIXTURE"):
        return json.load(open(os.environ["STATS_FIXTURE"]))
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": Q, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"})
    data = json.load(urllib.request.urlopen(req))
    if "errors" in data: raise SystemExit(data["errors"])
    return data["data"]["user"]

u = fetch()
repos = u["repositories"]["nodes"]
langs = {}
for r in repos:
    for e in r["languages"]["edges"]:
        n = e["node"]["name"]; langs.setdefault(n, [0, e["node"]["color"] or "#8b949e"]); langs[n][0] += e["size"]
top = sorted(langs.items(), key=lambda kv: -kv[1][0])[:6]
total = sum(v[0] for _, v in top) or 1
cc = u["contributionsCollection"]
stats = [("Commits (this year)", cc["totalCommitContributions"] + cc["restrictedContributionsCount"]),
         ("Public repositories", u["repositories"]["totalCount"]),
         ("Stars earned", sum(r["stargazerCount"] for r in repos)),
         ("Pull requests", u["pullRequests"]["totalCount"]),
         ("Contributed to", u["repositoriesContributedTo"]["totalCount"]),
         ("Followers", u["followers"]["totalCount"])]

T = {"dark": dict(bg="#0d1117", border="#30363d", text="#e6edf3", muted="#8b949e", accent="#a78bfa", track="#21262d"),
     "light": dict(bg="#ffffff", border="#d0d7de", text="#1f2328", muted="#59636e", accent="#6d28d9", track="#eaeef2")}
F = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
W, H = 410, 200
CSS = ".r{opacity:0;animation:f .5s ease-out forwards}@keyframes f{to{opacity:1}}@media (prefers-reduced-motion:reduce){.r{animation:none;opacity:1}}"

def head(t, title):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{title}">',
            f'<style>{CSS}</style>',
            f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="10" fill="{t["bg"]}" stroke="{t["border"]}"/>',
            f'<text x="22" y="34" font-family="{F}" font-size="15" font-weight="700" fill="{t["accent"]}">{title}</text>']

for name, t in T.items():
    s = head(t, "GitHub stats")
    for i, (lab, val) in enumerate(stats):
        c, r = divmod(i, 3); x = 22 + c * 195; y = 72 + r * 44
        s += [f'<g class="r" style="animation-delay:{i*.1:.1f}s">',
              f'<text x="{x}" y="{y}" font-family="{F}" font-size="22" font-weight="700" fill="{t["text"]}">{val:,}</text>',
              f'<text x="{x}" y="{y+16}" font-family="{F}" font-size="11.5" fill="{t["muted"]}">{esc(lab)}</text></g>']
    open(f"{OUT}/stats-{name}.svg", "w").write("\n".join(s + ["</svg>"]))

    s = head(t, "Most used languages")
    x = 22; bw = W - 44
    s.append(f'<rect x="22" y="50" width="{bw}" height="8" rx="4" fill="{t["track"]}"/>')
    s.append('<clipPath id="c"><rect x="22" y="50" width="%d" height="8" rx="4"/></clipPath><g clip-path="url(#c)">' % bw)
    for n, (sz, col) in top:
        w = bw * sz / total; s.append(f'<rect x="{x:.1f}" y="50" width="{w:.1f}" height="8" fill="{col}"/>'); x += w
    s.append("</g>")
    for i, (n, (sz, col)) in enumerate(top):
        c, r = divmod(i, 3); lx = 22 + c * 195; ly = 92 + r * 32
        s += [f'<g class="r" style="animation-delay:{i*.1:.1f}s"><circle cx="{lx+5}" cy="{ly-4}" r="5" fill="{col}"/>',
              f'<text x="{lx+16}" y="{ly}" font-family="{F}" font-size="13" font-weight="600" fill="{t["text"]}">{esc(n)}</text>',
              f'<text x="{lx+16}" y="{ly+15}" font-family="{F}" font-size="11.5" fill="{t["muted"]}">{100*sz/total:.1f}%</text></g>']
    open(f"{OUT}/langs-{name}.svg", "w").write("\n".join(s + ["</svg>"]))
print("stats cards written")
