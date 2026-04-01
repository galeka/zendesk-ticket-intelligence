
import json,time
import pandas as pd
from pathlib import Path
from dotenv import dotenv_values
from openai import OpenAI
from src.utils.pipeline_io import get_suffix_from_env,build_output_path,resolve_input_path

MODEL_NAME="gpt-4.1-mini"

def load_client():
    env=dotenv_values(Path(__file__).resolve().parents[2]/".env")
    return OpenAI(api_key=env["OPENAI_API_KEY"])

def build_prompt(product_category,service_category,summary,text):
    return f"""
Cluster this support ticket.

Product Category: {product_category}
Service Category: {service_category}
Summary: {summary}
Ticket Text: {text}

Return JSON:
cluster_name
cluster_reason
priority_level
"""

def main():
    suffix=get_suffix_from_env()
    input_file=resolve_input_path("analyzed_tickets",suffix,"csv")
    output_file=build_output_path("ticket_clusters",suffix,"csv")

    df=pd.read_csv(input_file)
    client=load_client()

    clusters=[]
    reasons=[]
    priorities=[]

    for _,row in df.iterrows():
        prompt=build_prompt(row["product_category"],row["service_category"],row["summary"],row["clean_text"])

        try:
            r=client.chat.completions.create(
                model=MODEL_NAME,
                temperature=0,
                response_format={"type":"json_object"},
                messages=[
                    {"role":"system","content":"Support clustering AI"},
                    {"role":"user","content":prompt}
                ]
            )

            j=json.loads(r.choices[0].message.content)
            clusters.append(j.get("cluster_name","Unclassified"))
            reasons.append(j.get("cluster_reason",""))
            priorities.append(j.get("priority_level","Medium"))

        except Exception:
            clusters.append("Unclassified")
            reasons.append("AI error")
            priorities.append("Medium")

        time.sleep(0.2)

    df["cluster_name"]=clusters
    df["cluster_reason"]=reasons
    df["priority_level"]=priorities

    df.to_csv(output_file,index=False)
    print("Saved:",output_file)

if __name__=="__main__":
    main()
