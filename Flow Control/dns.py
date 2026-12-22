from scapy.all import *

def dns_request(server_ip):
    if ":" in server_ip:
        ip = IPv6(server_ip)
    else:
        ip = IP(server_ip)
    packet = (
        ip/
        UDP(dport = 53)/
        DNS(rd = 1, qd = DNSQR(qname = "cisco.com", qtype = "A"))
    )
    response = sr1(packet, timeout = 3, verbose = 0)
    if response and response.haslayer(DNS):
        print(f"DNS response received from {server_ip}.")
        response.show()
    else:
        print("No DNS response received.")
