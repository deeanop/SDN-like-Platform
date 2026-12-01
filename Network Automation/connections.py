from netmiko import ConnectHandler
from netmiko.exceptions import NetmikoTimeoutException, NetmikoAuthenticationException
from getpass import getpass
from pathlib import Path
import yaml

CONFIG_DIR = Path("/home/deean/Projects/Licenta/Network Automation")
files = list()
devices = list()

def load_devices(config_dir):
    files = sorted(config_dir.glob("*.yml"))
    if not files:
        raise FileNotFoundError(
            f"There are not .yml files in the directory {config_dir}."
        )
    for file in files:
        with file.open(encoding = "utf-8") as yaml_file:
            config = yaml.safe_load(yaml_file)
        if "device" not in config:
            raise ValueError(
                f"There is not any device section in {yaml_file} file."
            )
        device = config["device"]
        for field in ["management_ipv4", "management_ipv6", "username", "device_type", "hostname"]:
            if not device.get(field):
                raise ValueError("The identification fields are missing in {yaml_file} file.")
        devices.append({"name": file.name, config: config})
    return devices

def test_connection(device_config, ssh_password, secret_password):
    connection = None
    connection_params = {
        "hostname": device_config["hostname"],
        "ipv4": device_config["management_ipv4"],
        "ipv6": device_config["management_ipv6"],
        "username": device_config["username"],
        "device_type": device_config["device_type"],
        "password": ssh_password,
        "secret_password": secret_password
    }
    try:
        connection = ConnectHandler(**connection_params)
        print(f"Connected to device {device_config["hostname"]}, with the ipv4 management address: {device_config["management_ipv4"]}, of type: {device_config["device_type"]}.")
    except NetmikoAuthenticationException:
        print(f"The authentication process failed at {device_config["hostname"]} device.")
    except NetmikoTimeoutException:
        print(f"Connection time exceeded for {device_config["hostname"]} device.")
    except Exception:
        print(f"Error with {device_config["hostname"]} device.")
    finally:
        if connection is not None:
            connection.disconnect()

def main():
    devices = load_devices(CONFIG_DIR)
    ssh_password = getpass("SSH Password: ")
    secret_password = getpass("Secret Password: ")
    for entry in devices:
        device_config = entry["config"]["device"]
        test_connection(device_config = device_config, ssh_password = ssh_password, secret_password = secret_password)
    if __name__ == "__main__":
        main()







