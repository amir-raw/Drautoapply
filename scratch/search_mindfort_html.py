import sys
sys.stdout.reconfigure(encoding='utf-8')
import httpx
import re

r = httpx.get("https://www.mindfort.ai/careers?job_id=95701#roles", follow_redirects=True)
html = r.text

print(f"HTML size: {len(html)}")

# Search for any job title or email or external link or modal or iframe in HTML
matches = re.findall(r'.{0,100}(?:job|apply|95701|founders|career|positions|openings).{0,100}', html, re.IGNORECASE)
print(f"Found {len(matches)} matches in HTML:")
for m in matches[:30]:
    clean = m.replace('\n', ' ').strip()
    print(f"  MATCH: {clean}")
