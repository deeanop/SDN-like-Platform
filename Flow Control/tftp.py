from scapy.all import *

def tftp_request(server_ip, filename):
    if ":" in server_ip:
        ip = IPv6(server_ip)
    else:
        ip = IP(server_ip)
    packet = (
        ip/
        UDP(dport = 69)/
        TFTP(op = 1, filename = filename, mode = "octet")
    )
    response = sr1(packet, timeout = 3, verbose = 0)
    if response and response.haslayer(TFTP):
        print(f"TFTP response received from {server_ip}.")
        response.show()
    else:
        print("No TFTP response received.")
