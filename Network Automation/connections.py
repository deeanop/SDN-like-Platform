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

def main():
    devices = load_devices(CONFIG_DIR)
    ssh_password = getpass("SSH Password: ")
    for entry in devices:
        device_config = entry["config"]["device"]
        test_connection(device_config = device_config, ssh_password = ssh_password)

if __name__ == "__main__":
    main()

