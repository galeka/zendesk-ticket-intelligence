
from pathlib import Path
from time import sleep
import pandas as pd
from dotenv import dotenv_values
from openai import OpenAI

from src.ai.summarizer import analyze_ticket
from src.utils.pipeline_io import get_suffix_from_env, build_output_path, resolve_input_path

MODEL_NAME="gpt-4.1-mini"

def load_openai_client():
    env=dotenv_values(Path(__file__).resolve().parents[2]/".env")
    return OpenAI(api_key=env["OPENAI_API_KEY"])

def infer_voc_sentiment(text:str)->str:
    text=str(text).lower()
    if any(k in text for k in ["urgent","angry","frustrated","complaint"]):
        return "Frustrated"
    if any(k in text for k in ["error","failed","issue","problem","cannot"]):
        return "Negative"
    if any(k in text for k in ["thanks","thank you","resolved","works now"]):
        return "Positive"
    return "Neutral"

def main():
    suffix=get_suffix_from_env()
    input_file=resolve_input_path("clean_tickets",suffix,"csv")
    output_file=build_output_path("analyzed_tickets",suffix,"csv")

    df=pd.read_csv(input_file)
    client=load_openai_client()

    summaries=[]
    product_categories=[]
    service_categories=[]
    root_causes=[]
    owner_teams=[]
    voc_sentiments=[]

    for _,row in df.iterrows():
        text=str(row.get("clean_text",""))

        try:
            result=analyze_ticket(client,MODEL_NAME,text)

            summaries.append(result.get("summary",""))
            product_categories.append(result.get("product_category","Others"))
            service_categories.append(result.get("service_category","Technical Support"))
            root_causes.append(result.get("root_cause","Unknown"))
            owner_teams.append(result.get("suggested_owner_team","Unknown"))
            voc_sentiments.append(infer_voc_sentiment(text))

        except Exception:
            summaries.append("ERROR")
            product_categories.append("Others")
            service_categories.append("Technical Support")
            root_causes.append("Error")
            owner_teams.append("Unknown")
            voc_sentiments.append("Neutral")

        sleep(0.2)

    df["summary"]=summaries
    df["product_category"]=product_categories
    df["service_category"]=service_categories
    df["root_cause"]=root_causes
    df["suggested_owner_team"]=owner_teams
    df["voc_sentiment"]=voc_sentiments

    df.to_csv(output_file,index=False)
    print("Saved:",output_file)

if __name__=="__main__":
    main()
