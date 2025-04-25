from pydantic import BaseModel
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from agents.agent import Agent
from llm.llm import LLM
from utils.logger import setup_logger
from storage.vector_store import VectorStore
from config.api_config_reader import ApiConfig
from config.config_reader import ConfigReader
from utils.prompt_cache import PromptCache
import yaml
from typing import List
from pydantic import BaseModel, Field

logger = setup_logger(__name__)

PROMPT_FILE_VECTOR_SEARCH = "agents/retrieve/prompt_vector_search.txt"
PROMPT_FILE_LLM_QUERY = "agents/retrieve/prompt_llm_query.txt"

class keyElement(BaseModel):
    elements: List
    #action: str


#class StepList(BaseModel):
 #   steps: List[Step] = Field(..., description="List of steps to be executed")

class RetrieveAgent(Agent):
    llm: LLM

    def __init__(self, llm: LLM):
        super().__init__()
        self.llm = llm
        config_reader = ConfigReader()
        self.llm_query = config_reader.get_or_default_bool("LLM_QUERY", False)
        logger.info("RetrieveAgent initialized.")

    def read_prompt(self, prompt_file) -> str:
        return PromptCache.get_prompt(prompt_file)

    def retrieve(self, state: dict, config: dict) -> dict:
        """
        Invokes the retrieve agent to search and retrieve chunks from the vector store.
        The user question is enhanced before executing the search.
        Args:
            state (messages): The current state
            config (dict): The configuration dictionary
        Returns:
            dict: The updated state with the agent response appended to messages
        """
        logger.info("---CALL RETRIEVE AGENT---")

        vector_store: VectorStore = config["configurable"]["vdb"]
        api_config_file: str = config["configurable"]["api_config_file"]
        api_desc_file: str = config["configurable"]["api_desc_file"]
        messages = state["messages"]
        question = messages[0].content
        search_query = None

        api_config_keys = ""
        if api_config_file is not None:
            api_config = ApiConfig(default_config_file_path=api_config_file, api_desc_file_path=api_desc_file)
            api_config_keys = api_config.read_api_config_keys()

        if self.llm_query:
            logger.info("LLM query flag is enabled. Query LLM to get keywords for vector search.")

            output_parser = PydanticOutputParser(pydantic_object=keyElement)

            prompt = PromptTemplate.from_template(
                self.read_prompt(PROMPT_FILE_LLM_QUERY))
            formatted_prompt = prompt.format(question=question)
            logger.debug("FORMATTED prompt: %s",formatted_prompt)
            response = self.llm.chat_completion(prompt=formatted_prompt)
            logger.debug("RAW LLM RESPONSE  : %s \n",response)
            llm_response = output_parser.parse(response)
            logger.debug("LLM RESPONSE : %s",llm_response)
            logger.debug("LLM query response: %s", response)
        else:
            # Extract the content of the message and enhance it to have better
            # results from the vector search
            prompt_template = PromptTemplate.from_template(self.read_prompt(
                PROMPT_FILE_VECTOR_SEARCH))
            search_query = prompt_template.format(user_message=messages[0].content,
                                            api_config_keys=api_config_keys)

        logger.debug("Invoking vector search with query: %s", llm_response.elements)
        response2: str = ""
        keyElementSet =  set()
        for item in llm_response.elements:
            key_value_pairs = [(key, value) for key, value in item.items()]
            queryString: str = "".join([key_value_pairs[0][1]])    
            keyElementSet.add(queryString)
            logger.info("Retrievel Agent : Sorted Set %s :",keyElementSet)
            
        for item in keyElementSet:
            queryString: str = "".join(item)
            logger.debug("Retrievel Agent : SET Value  =   = %s",queryString)
            docs_content = vector_store.retrieve(queryString)
            response1 = "\n\n".join(doc.page_content for doc in docs_content)
            response2 = "\n\n".join([response1,response2])
        logger.info("Vector search complete. Exiting retrieve method.")
        return {"messages": [response2]}
