from scapy.all import *

def syslog_request(server_ip, message = "<14>Test syslog from Scapy"):
    if ":" in server_ip:
        ip = IPv6(server_ip)
    else:
        ip = IP(server_ip)
    packet = (
        ip/
        UDP(dport = 514)/
        Raw(load = message)
    )
    sent = send(packet, verbose = 0, return_packets = True)
    if len(sent) > 0:
        print(f"Packet sent to {server_ip}.")
    else:
        print("Packet was not sent.")
