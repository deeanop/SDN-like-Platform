import requests

def http_request(server_ip):
    url = f"http://{server_ip}"
    try:
        response = requests.get(url, timeout = 5)
        print("HTTP request was transmitted successfully.\n"
              f"Status code: {response.status_code}.\n"
              f"Server: {response.headers.get("Server")}.\n"
              f"Response: {response.text[:500]}")
    except requests.exceptions.RequestException as e:
        print(f"HTTP error: {e}")

