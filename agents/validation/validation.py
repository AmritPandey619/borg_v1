import ast
from langchain_core.prompts import PromptTemplate
from llm.llm import LLM
from agents.agent import Agent
from utils.logger import setup_logger
from config.api_config_reader import ApiConfig
from typing import Literal
from agents.agent_state import AgentState
from config.config_reader import ConfigReader
from utils.prompt_cache import PromptCache
import threading

PROMPT_FILE = "agents/validation/promptRule.txt"
# LOOP_COUNT = 0

logger = setup_logger(__name__)
thread_local_storage = threading.local()

class ValidationAgent(Agent):
    llm: LLM
    def __init__(self, llm: LLM):
        super().__init__()
        self.llm = llm
        logger.info("ValidationAgent initialized.")
        config_reader = ConfigReader()
        self.max_val_loop_count = config_reader.get_config("MAX_VAL_LOOP_COUNT")

    def read_prompt(self) -> str:
        return PromptCache.get_prompt(PROMPT_FILE)

    def validate(self, state: dict, config: dict) -> dict:
        """
        Validation answer
        Args:
            state (messages): The current state
        Returns:
            dict: The updated state with validation response
        """
        logger.info("---CALL VALIDATION AGENT---")
        messages = state["messages"]
        question = messages[0].content
        docs = messages[1].content
        last_message = messages[-1]
        final_response = last_message.content
        # Prompt
        prompt = PromptTemplate.from_template(self.read_prompt())

     #   logger.debug("Query LLM with prompt: %s \n \n and question %s\n \n and Documents %s- \n\n and Final response %s \n\n",
          #           prompt, question, docs, final_response)
       # logger.debug("Query LLM with prompt: %s ",prompt)
       # logger.debug("Query LLM with Question: %s ",question)
       # logger.debug("Query LLM with Document: %s ",docs)
        formatted_prompt = prompt.format(context=docs, question=question, final_response=final_response     )
        logger.debug("Query LLM with formatted_prompt: %s ",formatted_prompt)
        response = self.llm.chat_completion(prompt=formatted_prompt)
        logger.debug("Validated response: %s", response)
        logger.info("Validated method complete.")   
        return {"messages": [response]}
    
    def check_for_rule_voilation(self,state: AgentState)->Literal["end","reiterate"]:
        """
        Check for rule violations in the validation response.
        Args:
            state (AgentState): The current agent state
        Returns:
            Literal["end","reiterate"]: The next action to take
        """
        try:
            messages = state["messages"]
            if not messages or len(messages) < 2:
                logger.error("Invalid message state: insufficient messages")
                return "end"
                
            last_message = messages[-2]
            response = last_message.content   
            
            # Ensure each thread has its own LOOP_COUNT
            if not hasattr(thread_local_storage, "LOOP_COUNT"):
                thread_local_storage.LOOP_COUNT = 0  

            thread_local_storage.LOOP_COUNT += 1  

            logger.debug("check_for_rule_voilation LAST VALIDATION RESPONSE : %s", response)
            logger.info("check_for_rule_voilation CURRENT LOOPCOUNT : %s", thread_local_storage.LOOP_COUNT)

            if "NO_RULE_VOILATION" in response:
                logger.info("check_for_rule_voilation NO RULE VIOLATION : CALLING END")
                thread_local_storage.LOOP_COUNT = 0
                return "end"
            else:
                if thread_local_storage.LOOP_COUNT >= self.max_val_loop_count:
                    logger.info("check_for_rule_voilation RULE VIOLATION AND MAX LOOP COUNT REACHED : CALLING END")
                    thread_local_storage.LOOP_COUNT = 0
                    return "end"
                else:
                    logger.info("check_for_rule_voilation RULE VIOLATION : CALLING REITERATE")
                    return "reiterate"
                    
        except Exception as e:
            logger.error(f"Error in check_for_rule_violation: {str(e)}")
            thread_local_storage.LOOP_COUNT = 0
            return "end"
            
        # finally:
        #     # Always reset the loop count in finally block
        #     thread_local_storage.LOOP_COUNT = 0
        #     logger.debug("check_for_rule_voilation: Loop count reset to 0")
        
        
       


