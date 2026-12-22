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
    commands.append("end")
    return commands

def configure_access_interfaces(config):
    commands = list()
    access_interfaces = config.get("interfaces", {}).get("access", [])
    for interface in access_interfaces:
        commands.extend([
            f"interface {interface['name']}",
            "switchport mode access",
            f"switchport access vlan {interface['vlan']}"
        ])
        port_security = interface.get("port_security", {})
        if port_security.get('enabled', True):
            commands.append("switchport port-security")
            maximum = port_security.get('maximum')
            if maximum:
                commands.append(f"switchport port-security maximum {maximum}")
            violation = port_security.get('violation')
            if violation:
                commands.append(f"switchport port-security violation {violation}")
            mode = port_security.get("mode")
            if mode == "sticky":
                commands.append("switchport port-security mac-address sticky")
            elif mode == "static":
                mac_address = interface.get("mac_address")
                if not mac_address:
                    raise ValueError(
                        f"Missing MAC address for static port security on {interface['name']}."
                    )
                commands.append(f"switchport port-security mac-address {mac_address}")
        if interface.get("ip_source_guard", True):
            commands.append("ip verify source")
    commands.append("end")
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
        if interface.get('dynamic_arp_inspection_trust', True):
            commands.append("ip arp inspection trust")
        if interface.get('dhcp_snooping_trust', True):
            commands.append("ip dhcp snooping trust")
    commands.append("end")
    return commands

def configure_unused_interfaces(config):
    commands = list()
    unused = config.get("interfaces", {}).get("unused_interfaces", {})
    if not unused:
        commands.append("end")
        return commands
    shutdown = unused.get("shutdown")
    serial = unused.get("Serial")
    if serial:
        for interface_type in ["Ethernet", "Serial"]:
            interface_data = unused.get(interface_type)
            if interface_data:
                interface_range = interface_data.get("range")
                if interface_range:
                    commands.append(f"interface range {interface_range}")
                    if shutdown:
                        commands.append("shutdown")
    else:
        unused_vlan = unused.get("vlan")
        interface_data = unused.get("Ethernet")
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
    commands.append("end")
    return commands

def configure_security(config):
    commands = list()
    security = config.get("security", {})
    if security.get("service_password_encryption", True):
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
    commands.append("end")
    return commands

def configure_time(config):
    commands = list()
    time_config = config.get("time", {})
    timezone = time_config.get("timezone")
    offset = time_config.get("offset_hours")
    if timezone is not None and offset is not None:
        commands.append(f"clock timezone {timezone} {offset}")
    ntp_ipv4 = time_config.get("ntp_server_ipv4")
    if ntp_ipv4:
        commands.append(f"ntp server {ntp_ipv4}")
    ntp_ipv6 = time_config.get("ntp_Server_ipv6")
    if ntp_ipv6:
        commands.append(f"ntp server {ntp_ipv6}")
    commands.append("end")
    return commands

def configure_spanning_tree(config):
    commands = list()
    spanning_tree = config.get("spanning_tree", {})
    if not spanning_tree:
        commands.append("end")
        return commands
    commands.append("spanning-tree mode rapid-pvst")
    access_ports = spanning_tree.get("access_ports", {})
    if access_ports:
        if access_ports.get("portfast"):
            commands.append("spanning-tree portfast default")
        if access_ports.get("bpduguard"):
            commands.append("spanning-tree portfast bpduguard default")
    roots = spanning_tree.get("root", [])
    if roots:
        for root in roots:
            role = root["role"]
            vlans = root["vlans"]
            if isinstance(vlans, int):
                vlans = [vlans]
            vlan_list = ",".join(map(str, vlans))
            commands.append(f"spanning-tree vlan {vlan_list} root {role}")
    commands.append("end")
    return commands

def configure_layer2_security(config):
    commands = list()
    security = config.get("security", {}).get("layer_2", {})
    if not security:
        commands.append("end")
        return commands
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
            commands.append(f"ip arp inspection vlan {vlan_list}")
    trunk_interfaces = config.get("interfaces", {}).get("trunk", [])
    for interface in trunk_interfaces:
        interface_name = interface['name']
        interface_commands = []
        if interface.get("dhcp_snooping_trust", False):
            interface_commands.append("ip dhcp snooping trust")
        if interface.get("dynamic_arp_inspection_trust", False):
            interface_commands.append("ip arp inspection trust")
        if interface_commands:
            commands.append(f"interface {interface_name}")
            commands.extend(interface_commands)
    commands.append("end")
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
    commands.append("end")
    return commands

def configure_etherchannels(config):
    commands = list()
    etherchannels = config.get("interfaces", {}).get("etherchannels", [])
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
    commands.append("end")
    return commands

def configure_svis(config):
    commands = list()
    svis = config.get("interfaces", {}).get("SVIs", [])
    if not svis:
        commands.append("end")
        return commands
    for svi in svis:
        name = svi["name"]
        ipv4_address = svi["ipv4"].get("address")
        ipv4_mask = svi["ipv4"].get("mask")
        ipv6_address = svi["ipv6"].get("address")
        prefix = svi["ipv6"].get("prefix")
        commands.append(f"interface {name}")
        if ipv4_address and ipv4_mask:
            commands.append(f"ip address {ipv4_address} {ipv4_mask}")
        if ipv6_address and prefix:
            commands.append(f"ipv6 address {ipv6_address}/{prefix}")
        if not svi["shutdown"]:
            commands.append("no shutdown")
        standby = svi.get("standby")
        if standby:
            standby_version = standby.get("version")
            commands.append(f"standby version {standby_version}")
            groups = standby.get("groups", [])
            for group in groups:
                group_id = group["id"]
                ipv4 = group.get("ipv4")
                ipv6 = group.get("ipv6")
                priority = group.get("priority")
                preempt = group.get("preempt")
                if ipv4:
                    commands.append(f"standby {group_id} ip {ipv4}")
                if ipv6:
                    commands.append(f"standby {group_id} ipv6 {ipv6}/{prefix}")
                if priority is not None:
                    commands.append(f"standby {group_id} priority {priority}")
                if preempt:
                    commands.append(f"standby {group_id} preempt")
    commands.append("end")
    return commands

def configure_no_switchport_interfaces(config):
    commands = list()
    no_switchport = config.get("interfaces", {}).get("no_switchport", [])
    if not no_switchport:
        commands.append("end")
        return commands
    for interface in no_switchport:
        name = interface.get("name")
        commands.append(f"interface {name}")
        description = interface.get("description")
        if description:
            commands.append(f"description {description}")
        ipv4_address = interface["ipv4"].get("address")
        ipv4_mask = interface["ipv4"].get("mask")
        ipv6_address = interface["ipv6"].get("address")
        prefix = interface["ipv6"].get("prefix")
        if ipv4_address and ipv4_mask:
            commands.append(f"ip address {ipv4_address} {ipv4_mask}")
        if ipv6_address and prefix:
            commands.append(f"ipv6 address {ipv6_address}/{prefix}")
        if not interface["shutdown"]:
            commands.append("no shutdown")
        standby = interface.get("standby")
        if standby:
            standby_version = standby["version"]
            commands.append(f"standby version {standby_version}")
            groups = standby.get("groups", [])
            for group in groups:
                group_id = group["id"]
                ipv4 = group.get("ipv4")
                ipv6 = group.get("ipv6")
                priority = group.get("priority")
                preempt = group.get("preempt")
                if ipv4:
                    commands.append(f"standby {group_id} ip {ipv4}")
                if ipv6:
                    commands.append(f"standby {group_id} ipv6 {ipv6}/{prefix}")
                if priority is not None:
                    commands.append(f"standby {group_id} priority {priority}")
                if preempt:
                    commands.append(f"standby {group_id} preempt")
    commands.append("end")
    return commands

def configure_subinterfaces(config):
    commands = list()
    subinterfaces = config.get("interfaces", {}).get("subinterfaces", [])
    if not subinterfaces:
        commands.append("end")
        return commands
    for subinterface in subinterfaces:
        name = subinterface.get("name")
        commands.append(f"interface {name}")
        encapsulation_vlan = subinterface.get("vlan_id")
        commands.append(f"encapsulation dot1q {encapsulation_vlan}")
        description = subinterface.get("description")
        if description:
            commands.append(f"description {description}")
        ipv4_address = subinterface["ipv4"].get("address")
        ipv4_mask = subinterface["ipv4"].get("mask")
        helper_address = subinterface["ipv4"].get("helper_address")
        ipv6_address = subinterface["ipv6"].get("address")
        prefix = subinterface["ipv6"].get("prefix")
        dhcp_relay_destination = subinterface["ipv6"].get("dhcp_relay_destination")
        nd_other_config_flag = subinterface["ipv6"].get("nd_other_config_flag")
        if ipv4_address and ipv4_mask:
            commands.append(f"ip address {ipv4_address} {ipv4_mask}")
        if helper_address:
            commands.append(f"ip helper-address {helper_address}")
        if ipv6_address and prefix:
            commands.append(f"ipv6 address {ipv6_address}/{prefix}")
        if dhcp_relay_destination:
            commands.append(f"ipv6 dhcp relay destination {dhcp_relay_destination}")
        if nd_other_config_flag:
            commands.append(f"ipv6 nd other-config-flag")
        standby = subinterface.get("standby")
        if standby:
            standby_version = standby["version"]
            commands.append(f"standby version {standby_version}")
            groups = standby.get("groups", [])
            for group in groups:
                group_id = group["id"]
                ipv4 = group.get("ipv4")
                ipv6 = group.get("ipv6")
                priority = group.get("priority")
                preempt = group.get("preempt")
                if ipv4:
                    commands.append(f"standby {group_id} ip {ipv4}")
                if ipv6:
                    commands.append(f"standby {group_id} ipv6 {ipv6}/{prefix}")
                if priority is not None:
                    commands.append(f"standby {group_id} priority {priority}")
                if preempt:
                    commands.append(f"standby {group_id} preempt")
    commands.append("end")
    return commands

def configure_static_routes(config):
    commands = list()
    routes = config.get("routes")
    if not routes:
        commands.append("end")
        return commands
    ipv4_static_routes = routes.get("static_routes", {}).get("ipv4", [])
    for route in ipv4_static_routes:
        destination = route["destination"]
        mask = route["mask"]
        next_hop = route["next_hop"]
        commands.append(f"ip route {destination} {mask} {next_hop}")
    ipv6_static_routes = routes.get("static_routes", {}).get("ipv6", [])
    for route in ipv6_static_routes:
        destination = route["destination"]
        next_hop = route["next_hop"]
        commands.append(f"ipv6 route {destination} {next_hop}")
    commands.append('end')
    return commands

def configure_dhcp(config):
    commands = list()
    dhcp = config.get("dhcp", {})
    if not dhcp:
        commands.append("end")
        return commands
    dhcpv4 = dhcp.get("ipv4", [])
    for pool in dhcpv4:
        excluded_addresses = pool.get("excluded_addresses", [])
        for address_range in excluded_addresses:
            start = address_range.get("start")
            end = address_range.get("end")
            if start and end:
                commands.append(f"ip dhcp excluded-address {start} {end}")
        pool_name = pool.get("pool_name")
        commands.append(f"ip dhcp pool {pool_name}")
        network = pool.get("network")
        mask = pool.get("mask")
        default_router = pool.get("default_router")
        dns_server = pool.get("dns_server")
        commands.extend([
            f"network {network} {mask}",
            f"default-router {default_router}",
            f"dns-server {dns_server}"
        ])
    dhcpv6 = dhcp.get("ipv6", [])
    for pool in dhcpv6:
        pool_name = pool.get("pool_name")
        commands.append(f"ipv6 dhcp pool {pool_name}")
        network = pool.get("network")
        dns_server = pool.get("dns_server")
        if network:
            commands.append(f"address prefix {network}")
        if dns_server:
            commands.append(f"dns-server {dns_server}")
    commands.append("end")
    return commands

def configure_eigrp(config):
    commands = list()
    routes = config.get("routes", {})
    if not routes:
        commands.append("end")
        return commands
    else:
        dynamic_routes = routes.get("dynamic_routes", {})
        if not dynamic_routes:
            commands.append("end")
            return commands
    protocols = routes.get("dynamic_routes", {}).get("protocol", [])
    for protocol in protocols:
        if protocol.get("name") != "eigrp":
            continue
        autonomous_system = protocol.get("autonomous_system")
        router_id = protocol.get("router_id")
        commands.append(f"router eigrp {autonomous_system}")
        if router_id:
            commands.append(f"eigrp router-id {router_id}")
        networks = protocol.get("eigrpv2", {}).get("networks", [])
        for network in networks:
            ipv4_address = network.get("ipv4")
            wildcard = network.get("wildcard")
            if ipv4_address and wildcard:
                commands.append(f"network {ipv4_address} {wildcard}")
        ipv6_interfaces = protocol.get("eigrpv3", {}).get("interfaces", [])
        for interface in ipv6_interfaces:
            name = interface.get("name")
            if name:
                commands.extend([
                    f"interface {name}",
                    f"ipv6 eigrp {autonomous_system}"
                ])
    commands.append("end")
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
        configure_etherchannels,
        configure_svis,
        configure_no_switchport_interfaces,
        configure_subinterfaces,
        configure_static_routes,
        configure_dhcp,
        configure_eigrp
    ]
    commands.extend([
        "enable",
        "configure terminal"
        ])
    for function in configuration_functions:
        commands.append("configure terminal")
        commands.extend(function(config))
    commands.append("end")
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

