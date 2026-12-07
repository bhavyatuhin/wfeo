
import requests

url = "https://maps.mail.ru/osm/tools/overpass/api/interpreter"

query = """
[out:json][timeout:25];
way[highway](23.845,90.255,23.855,90.265);
out tags 5;
"""

headers = {
    "User-Agent": "SavarTransportResilience/1.0 (academic research project)"
}

try:
    response = requests.post(
        url,
        data={"data": query},
        headers=headers,
        timeout=(15, 45),
    )
    print("HTTP:", response.status_code)
    print(response.text[:2000])

except requests.RequestException as error:
    print("REQUEST FAILED:", type(error).__name__, error)
