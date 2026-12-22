from scapy.all import *

def ntp_request(server_ip):
    if ":" in server_ip:
        ip = IPv6(server_ip)
    else:
        ip = IP(server_ip)
    packet = (
        ip/
        UDP(dport = 123)/
        NTP(version = 4, mode = 3)
    )
    response = sr1(packet, timeout = 3, verbose = 0)
    if response and response.haslayer(NTP):
        print(f"NTP response received from {server_ip}.")
        response.show()
    else:
        print("No NTP response received.")
