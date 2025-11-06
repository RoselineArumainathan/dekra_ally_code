import azure.functions as func
import logging
from os.path import basename, splitext
import tempfile
import os
from azure.storage.blob import BlobServiceClient
from . import policy_indexing

def main(blob: func.InputStream):
    logging.info("Blob trigger function is triggered.")
    logging.info(f"Blob name: {blob.name}, Size: {blob.length} bytes")

    try:
        filename = basename(blob.name)
        _, file_ext = splitext(filename)

        if file_ext.lower() == '.docx':
            suffix = '.docx'
        elif file_ext.lower() == '.pdf':
            suffix = '.pdf'
        else:
            raise ValueError(f"Unsupported file extension: {file_ext}")

        logging.info(f"Processing file with suffix: {suffix}")

        # Get system temp directory and create a temporary file
        temp_dir = tempfile.gettempdir()
        temp_file = tempfile.NamedTemporaryFile(suffix=suffix, delete=False, dir=temp_dir)
        tmp_file_path = temp_file.name
        temp_file.close()  # Close it because Azure SDK will write to it directly

        logging.info(f"Temporary file will be created at {tmp_file_path}")

        # Download the blob directly to the temp file
        connection_string = "DefaultEndpointsProtocol=https;AccountName=dekradocuments;AccountKey=T5DhzwX9P9/cWxQcmIywjal45+IV+WNi8+X4KbcOknmqXhLQH5GWc8HYeg+TJiRnDjkVonIc98ev+ASt3+KpeA==;EndpointSuffix=core.windows.net"
        blob_service_client = BlobServiceClient.from_connection_string(connection_string)
        container_name = "policydocuments"
        container_client = blob_service_client.get_container_client(container_name)
        filename = basename(blob.name)
        blob_client = container_client.get_blob_client(filename)
        

        with open(tmp_file_path, "wb") as file:
            download_stream = blob_client.download_blob()
            download_stream.readinto(file)

        with open(tmp_file_path, "rb") as file:  # 'rb' for reading in binary mode
            content = file.read()
            logging.info(len(content))
            logging.info(content) #coming perfectly.


        logging.info(f"Blob downloaded directly to {tmp_file_path}")

        try:
            # Process the file using its path
            result = policy_indexing.process_blob(filename, tmp_file_path)
            logging.info("✅ Document processed successfully.")
        finally:
            # Clean up: delete the temporary file
            if os.path.exists(tmp_file_path):
                os.remove(tmp_file_path)
                logging.info(f"Temporary file {tmp_file_path} deleted.")

    except Exception as e:
        logging.exception("❌ Unhandled exception while processing blob")
        raise  # Re-raise to signal failure to Azure
