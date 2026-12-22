import paramiko

def sftp_request(server_ip, username, password, local_file, remote_file):
    try:
        transport = paramiko.Transport((server_ip, 22))
        transport.connect(username = username, password = password)
        sftp = paramiko.SFTPClient.from_transport(transport)
        sftp.put(local_file, remote_file)
        print(f"The file was loaded successfully in {sftp.listdir(".")}.")
        sftp.close()
        transport.close()
    except Exception as e:
        print(f"SFTP error: {e}")
