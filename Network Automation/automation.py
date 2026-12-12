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

def test_connection(device_config, commands, ssh_password, dry_run = True):
    connection = None
    host = (
        device_config.get("management_ipv4") or
        device_config.get("management_ipv6")
    )
    connection_params = {
        "host": host,
        "username": device_config["username"],
        "device_type": device_config["device_type"],
        "password": ssh_password,
    }
    try:
        connection = ConnectHandler(**connection_params)
        print(f"Connected to device {device_config['hostname']} at {host}, type: {device_config['device_type']}.")
        if dry_run:
            print("Configuration preview\n")
            for command in commands:
                print(command)
            print("End of preview\n")
        else:
            if commands:
                output = connection.send_config_set(commands)
                print("COnfiguration output:\n")
                print(output)
                connection.save_config()
                print(f"Configuration saved on {device_config['hostname']}")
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
                        f"Missing MAC address for static port security on {interface['name']}."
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
        if interface.get('dynamic_arp_inspection_trust', 'true'):
            commands.append("ip arp inspection trust")
        if interface.get('dhcp_snooping_trust', 'true'):
            commands.append("ip dhcp snooping trust")
    return commands

def configure_unused_interfaces(config):
    commands = list()
    unused = config.get("interfaces", {}).get("unused_interfaces", {})
    if not unused:
        return commands
    unused_vlan = unused.get("vlan")
    shutdown = unused.get("shutdown")
    for interface_type in ["Ethernet", "Serial"]:
        interface_data = unused.get(interface_type)
        if interface_data:
            interface_range = interface_data.get("range")
            if interface_range:
                commands.extend([
                    f"interface range {interface_range}",
                    "switchport mode access",
                    f"switchport access vlan {unused_vlan}"
                ])
                if shutdown:
                    commands.append("shutdown")
    return commands

def configure_security(config):
    commands = list()
    security = config.get("security", {})
    if security.get("service_password_encryption", "true"):
        commands.append("service password-encryption")
    banner = security.get("banner")
    if banner:
        commands.append(f"banner motd #{banner}#")
    for line_type in ["console", "vty"]:
        line_config = security.get(line_type, {})
        timeout = line_config.get("exec_timeout", {})
        if timeout:
            commands.extend([
                f"line {line_type}",
                f"exec-timeout {timeout.get('minutes', 0)} {timeout.get('seconds', 0)}"
            ])
    login_block = security.get("logic_block", {})
    if login_block:
        commands.append(f"login block-for {login_block['block_seconds']} attempts {login_block['attempts']} within {login_block['within_seconds']}")
    return commands

def configure_time(config):
    commands = list()
    time_config = config.get("time", {})
    timezone = time_config.get("timezone")
    offset = time_config.get("offset_hours")
    if timezone is not None and offset is not None:
        commands.append(f"clock timezone {timezone} {offset}")
    ntp_ipv4 = timezone.get("ntp_server_ipv4")
    if ntp_ipv4:
        commands.append(f"ntp server {ntp_ipv4}")
    ntp_ipv6 = timezone.get("ntp_Server_ipv6")
    if ntp_ipv6:
        commands.append(f"ntp server {ntp_ipv6}")
    return commands

def configure_spanning_tree(config):
    commands = list()
    spanning_tree = config.get("spanning_tree", {})
    if not spanning_tree:
        return commands
    commands.append("spanning-tree mode rapid-pvst")
    access_ports = spanning_tree.get("access_ports", {})
    if access_ports:
        if access_ports.get("portfast"):
            commands.append("spanning-tree portfast default")
        if access_ports.get("bpduguard"):
            commands.append("spanning_tree portfast bpduguard default")
    roots = spanning_tree.get("root", [])
    if roots:
        for root in roots:
            role = root["role"]
            vlans = root["vlans"]
            if isinstance(vlans, int):
                vlans = [vlans]
            vlan_list = ",".join(map(str, vlans))
            commands.append(f"spanning-tree vlan {vlan_list} role {role}")
    return commands

def configure_layer2_security(config):
    commands = list()
    security = config.get("security", {}).get("layer_2", {})
    dhcp = security.get("dhcp_snooping", {})
    if dhcp:
        commands.append("ip dhcp snooping")
        vlans = dhcp.get("vlans", [])
        if vlans:
            vlan_list = ",".join(str(vlan) for vlan in vlans)
            commands.append(f"ip dhcp snooping vlan {vlan_list}")
    dai = security.get("dynamic_arp_inspection", {})
    if dai:
        vlans = dai.get("vlans", [])
        if vlans:
            vlan_list = ",".join(str(vlan) for vlan in vlans)
            commands.append(f"ip arp inspection {vlan_list}")
    trunk_interfaces = config.get("interfaces", {}).get("trink", [])
    for interface in trunk_interfaces:
        interface_name = interface['name']
        interface_commands = []
        if interface.get("dhcp_snooping_trust", "false"):
            interface_commands.append("ip dhcp snooping trunst")
        if interface.get("dynamic_arp_inspection_trust", "false"):
            interface_commands.append("ip arp inspection trust")
        if interface_commands:
            commands.append(f"interface {interface_name}")
            commands.extend(interface_commands)
    return commands

def configure_ip_source_bindings(config):
    commands = list()
    access_interfaces = config.get("interfaces", {}).get("access", [])
    for interface in access_interfaces:
        mac_address = interface.get("mac_address")
        ipv4_address = interface.get("ipv4_address")
        vlan = interface["vlan"]
        interface_name = interface["name"]
        commands.append(f"ip source binding {mac_address} vlan {vlan} {ipv4_address} interface {interface_name}")
    return commands

def configure_etherchannels(config):
    commands = list()
    etherchannels = config.get("etherchannels", [])
    for channel in etherchannels:
        group = channel["group"]
        protocol = channel["protocol"]
        mode = channel["mode"]
        interfaces = channel["interfaces"]
        if protocol == "lacp":
            valid_modes = ["active", "passive"]
        elif protocol == "pagp":
            valid_modes = ["desirable", "auto"]
        else:
            raise ValueError(f"Unknown etherchannel protocol: {protocol}.")
        if mode not in valid_modes:
            raise ValueError(f"{mode} is not valid for the {protocol} protocol.")
        for interface in interfaces:
            commands.extend([
                f"interface {interface}",
                f"channel-group {group} mode {mode}",
                "no shutdown"
            ])
        commands.append(f"interface port-channel {group}")
        interface_type = channel.get("type", "trunk")
        if interface_type:
            commands.append("switchport mode trunk")
            allowed_vlans = channel.get("allowed_vlans", [])
            if allowed_vlans:
                vlan_list = ",".join(str(vlan) for vlan in allowed_vlans)
                commands.append(f"switchport trunk allowed vlan {vlan_list}")
            native_vlan = channel.get("native_vlan")
            if native_vlan is not None:
                commands.append(f"switchport trunk native vlan {native_vlan}")
    return commands

def generate_configuration(config):
    commands = list()
    configuration_functions = [
        configure_vlans,
        configure_access_interfaces,
        configure_trunk_interfaces,
        configure_unused_interfaces,
        configure_security,
        configure_time,
        configure_spanning_tree,
        configure_layer2_security,
        configure_ip_source_bindings,
        configure_etherchannels
    ]
    for function in configuration_functions:
        commands.extend(function(config))
    return commands


def main():
    devices = load_devices(CONFIG_DIR)
    ssh_password = getpass("SSH Password: ")
    DRY_RUN = True
    for entry in devices:
        device_config = entry["config"]["device"]
        full_config = entry["config"]
        print(f"Processing device: {device_config['hostname']}")
        commands = generate_configuration(full_config)
        test_connection(device_config = device_config, commands = commands, ssh_password = ssh_password, dry_run = DRY_RUN)

