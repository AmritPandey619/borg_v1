# from openai import OpenAI

# client = OpenAI(
#     api_key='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',  # This is the default and can be omitted
# )

# def generate_robot_test(description):
#     """
#     Converts a textual test description into a Robot Framework test case using OpenAI's API.
#     """
#     prompt = f"Convert the following test description into a Robot Framework test case:\n\n{description}\n\nRobot Test Case:"
    
#     response = client.chat.completions.create(
#         model="gpt-4o-mini",
#         messages=[{"role": "user", "content": prompt}],
#         max_tokens=300
#     )
    
#     return response["choices"][0]["message"]["content"].strip()
    

import google.generativeai as genai
from flask import  jsonify
# Set your API key
genai.configure(api_key="AIzaSyBAbzoDPpkvC78MrZSRrAds7utpaPkDErQ")

def generate_robot_test(description):
    # """
    # Converts a textual test description into a Robot Framework test case using OpenAI's API.
    # """
    # prompt = f"Convert the following test description into a Robot Framework test case:\n\n{description}\n\nRobot Test Case:"
    
    model = genai.GenerativeModel("gemini-pro")

    response = model.generate_content(description)
    print(response)
    generated_text = response.text  # Extract text content

    return generated_text
