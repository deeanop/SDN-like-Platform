from scapy.all import *

def sip_request(server_ip):
    sip_message = (
        "OPTIONS sip:asterisk@192.168.1.50 SIP/2.0\r\n"
        "Via: SIP/2.0/UDP 192.168.1.10:5060;branch=z9hG4bK12345\r\n"
        "Max-Forwards: 70\r\n"
        "From: <sip:client@192.168.1.10>;tag=12345\r\n"
        "To: <sip:asterisk@192.168.1.50>\r\n"
        "Call-ID: test123@192.168.1.10\r\n"
        "CSeq: 1 OPTIONS\r\n"
        "Contact: <sip:client@192.168.1.10:5060>\r\n"
        "Content-Length: 0\r\n"
        "\r\n"
    )
    if ":" in server_ip:
        ip = IPv6(server_ip)
    else:
        ip = IP(server_ip)
    packet = (
        ip/
        UDP(sport = 5060, dport = 5060)/
        Raw(load = sip_message)
    )
    response = sr1(packet, timeout = 3, verbose = 0)
    if response:
        print(f"SIP response received from {server_ip}.")
        response.show()
    else:
        print("No SIP response received.")
