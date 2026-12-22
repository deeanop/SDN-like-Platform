from scapy.all import *
from scapy.layers.radius import *
import os
def radius_request(server_ip, username, password, secret):
    authenticator = os.urandom(16)
    radius = Radius(
        code = 1,
        id = 1,
        authenticator = authenticator
    )
    if ":" in server_ip:
        ip = IPv6(server_ip)
    else:
        ip = IP(server_ip)
    username_attr = RadiusAttr_User_Name(value = username)
    password_attr = RadiusAttr_User_Password.encrypt(radius, password, secret)
    radius.attrbutes = [username_attr, password_attr]
    packet = (
        ip/
        UDP(dport = 1812)/
        radius
    )
    response = sr1(packet, timeout = 3, verbose = 0)
    if response and response.haslayer(Radius):
        code = response[Radius].code
        if code == 2:
            print("Authentication accepted.")
        elif code == 3:
            print("Authentication rejected.")
        elif code == 11:
            print("Additional authentication required.")
        else:
            print(f"Unknown Radius response: {code}.")
        response.show()
    else:
        print("No Radius response received.")
