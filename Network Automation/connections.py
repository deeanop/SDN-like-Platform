from netmiko import ConnectHandler
from netmiko.exceptions import NetmikoTimeoutException, NetmikoAuthenticationException
from getpass import getpass
from pathlib import Path
import yaml

CONFIG_DIR = Path("/home/deean/Projects/Licenta/Network Automation")

def load_devices(config_dir):
    devices = list()
    files = sorted(config_dir.glob("*.yml"))
    if not files:
        raise FileNotFoundError(
            f"There are not .yml files in the directory {config_dir}."
        )
    for file in files:
        with file.open(encoding = "utf-8") as yaml_file:
            config = yaml.safe_load(yaml_file)
        if not isinstance(config, dict) or not isinstance(config.get("device"), dict):
            raise ValueError(
                f"There is not any device section in {file.name} file."
            )
        device = config["device"]
        for field in ["username", "device_type", "hostname"]:
            if not device.get(field):
                raise ValueError(f"The identification fields are missing in {file.name} file.")
        if not device.get("management_ipv4") and not device.get("management_ipv6"):
            raise ValueError(
                f"Missing management addresses in {file.name}. "
            )
        devices.append({"name": file.name, "config": config})
    return devices

def test_connection(device_config, ssh_password):
    connection = None
    host = (device_config.get("management_ipv4") or device_config.get("management_ipv6"))
    connection_params = {
        "host": host,
        "username": device_config["username"],
        "device_type": device_config["device_type"],
        "password": ssh_password,
    }
    try:
        connection = ConnectHandler(**connection_params)
        print(f"Connected to device {device_config['hostname']} at {host}, type: {device_config['device_type']}.")
    except NetmikoAuthenticationException:
        print(f"The authentication process failed at {device_config['hostname']} device.")
    except NetmikoTimeoutException:
        print(f"Connection time exceeded for {device_config['hostname']} device.")
    except Exception as error:
        print(f"Error with {device_config['hostname']} device: {error}.")
    finally:
        if connection is not None:
            connection.disconnect()

def configure_vlans(config):
    commands = list()
    for vlan in config.get("vlans", []):
        commands.extend([
            f"vlan {vlan['id']}",
            f"name {vlan['name']}"
        ])
    return commands

def configure_access_interfaces(config):
    commands = list()
    access_interfaces = config.get("interfaces", {}).get("access", [])
    for interface in access_interfaces:
        commands.extend([
            f"interface {interface['name']}",
            "switchport mode access"
            f"switchport access vlan {interface['vlan']}"
        ])
        port_security = interface.get("port_security", {})
        if port_security.get('enabled', 'true'):
            commands.append("switchport port-security")
            maximum = port_security.get('maximum')
            if maximum:
                commands.append("switchport port-security maximum {maximum}")
            violation = port_security.get('violation')
            if violation:
                commands.append("switchport port-security violation {violation}")
            mode = port_security.get("mode")
            if mode == "sticky":
                commands.append("switchport port-security mac-address sticky")
            elif mode == "static":
                mac_address = interface.get("mac_address")
                if not mac_address:
                    raise ValueError(
                        f"Missing MAC address for static port security on {interface["name"]}."
                    )
                commands.append("switchport port-security mac-address {mac_address}")
        if interface.get("ip_source_guard", 'true'):
            commands.append("ip verify source")
    return commands

def configure_trunk_interfaces(config):
    commands = list()
    trunk_interfaces = config.get("interfaces", {}).get("trunk", [])
    for interface in trunk_interfaces:
        commands.extend([
            f"interface {interface['name']}",
            "switchport trunk encapsulation dot1q",
            "switchport mode trunk"
        ])
        allowed_vlans = interface.get("allowed_vlans")
        if allowed_vlans:
            vlan_list = ",".join(map(str, allowed_vlans))
            commands.append(f"switchport trunk allowed vlan {vlan_list}")
        native_vlan = interface.get('native_vlan')
        if native_vlan:
            commands.append(f"switchport trunk native vlan {native_vlan}")
    return commands
def main():
    devices = load_devices(CONFIG_DIR)
    ssh_password = getpass("SSH Password: ")
    for entry in devices:
        device_config = entry["config"]["device"]
        test_connection(device_config = device_config, ssh_password = ssh_password)

