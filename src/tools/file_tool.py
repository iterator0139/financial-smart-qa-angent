from src.utils.logger import get_logger
from src.prompts.select_file_prompt import TITLE_INFO
log = get_logger()


def select_file(query: str) -> str:
    """
    Select the file, return doc id
    """
    log.info(f"[DEBUG] select_file: {query}")
    return "select_file"


def check_file_info() -> str:
    """
    Check the file info, return all file title
    """
    log.info(f"[DEBUG] check_file_info")
    return TITLE_INFO

