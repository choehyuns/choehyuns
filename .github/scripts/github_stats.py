"""공개 저장소의 내 커밋을 집계해 README 의 stats 구간을 갱신한다."""
import collections, datetime, json, os, re, sys, urllib.request

USER = 'choehyuns'
KST = datetime.timezone(datetime.timedelta(hours=9))
TOKEN = os.environ.get('GITHUB_TOKEN')
API = 'https://api.github.com'


def call(url, body=None):
    head = {'Accept': 'application/vnd.github+json', 'User-Agent': 'profile-stats'}
    if TOKEN:
        head['Authorization'] = 'Bearer ' + TOKEN
    data = json.dumps(body).encode() if body else None
    with urllib.request.urlopen(urllib.request.Request(url, data, head), timeout=30) as r:
        return json.load(r)


def pages(url):
    n = 1
    while True:
        part = call(f'{url}&per_page=100&page={n}')
        yield from part
        if len(part) < 100:
            return
        n += 1


def rows(items, unit):
    total = sum(v for _, v in items) or 1
    out = []
    for name, v in items:
        fill = round(v / total * 25)
        out.append(f"{name:<18}{f'{v} {unit}':<14}{'█' * fill}{'░' * (25 - fill)}  {v / total * 100:5.1f} %")
    return '```text\n' + '\n'.join(out) + '\n```'


repos = [r for r in pages(f'{API}/users/{USER}/repos?type=owner') if not r['fork'] and not r['private']]
hours, days, langs, seen = collections.Counter(), collections.Counter(), collections.Counter(), set()
for r in repos:
    if r['language']:
        langs[r['language']] += 1
    for c in pages(f"{API}/repos/{USER}/{r['name']}/commits?sha={r['default_branch']}"):
        # author 검색은 일부 커밋을 빠뜨려 직접 거른다
        if (c['author'] or {}).get('login') != USER or c['sha'] in seen or len(c['parents']) > 1:
            continue
        seen.add(c['sha'])
        t = datetime.datetime.fromisoformat(c['commit']['author']['date'].replace('Z', '+00:00')).astimezone(KST)
        hours[t.hour] += 1
        days[t.weekday()] += 1
if not seen:
    sys.exit('커밋을 찾지 못해 README 를 그대로 둠')

year = datetime.datetime.now(KST).year
facts = []
if TOKEN:
    q = '{user(login:"%s"){contributionsCollection{contributionCalendar{totalContributions}}}}' % USER
    n = call(API + '/graphql', {'query': q})['data']['user']['contributionsCollection']['contributionCalendar']['totalContributions']
    facts.append(f'🏆 **{n:,}** contributions in the last year')
facts += [f'📝 **{len(seen):,}** commits in public repositories', f'📦 **{len(repos)}** public repositories']

parts = [('🌞 Morning', range(6, 12)), ('🌆 Daytime', range(12, 18)), ('🌃 Evening', range(18, 24)), ('🌙 Night', range(0, 6))]
by_part = [(name, sum(hours[h] for h in hs)) for name, hs in parts]
top = max(by_part, key=lambda x: x[1])[0]
names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
by_day = [(names[i], days[i]) for i in range(7)]
best = max(by_day, key=lambda x: x[1])[0]
text = '\n\n'.join([
    '<br>\n'.join(facts),
    f'**{top.split()[0]} Mostly coding in the {top.split()[1].lower()}**', rows(by_part, 'commits'),
    f'**📅 Most productive on {best}**', rows(by_day, 'commits'),
    f'**💻 Mostly coding in {langs.most_common(1)[0][0]}**', rows(langs.most_common(5), 'repos'),
])
s = open('README.md', encoding='utf-8').read()
new, n = re.subn(r'(<!-- stats:start -->\n).*?(\n<!-- stats:end -->)', lambda m: m[1] + text + m[2], s, flags=re.S)
if n != 1:
    sys.exit('README 에 stats 표시가 없음')
open('README.md', 'w', encoding='utf-8').write(new)
