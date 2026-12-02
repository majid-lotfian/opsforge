"""Calculate observed token charges using explicitly supplied rates."""
import argparse
import json
from pathlib import Path
from decimal import Decimal

def calculate(rows, rates):
    fields = {"chat_input_tokens":"chat_input", "chat_output_tokens":"chat_output",
              "embedding_tokens":"embedding"}
    totals = {key:0 for key in fields}
    missing = {key:0 for key in fields}
    for row in rows:
        for key in fields:
            value = row.get("metrics", {}).get(key)
            if isinstance(value, int) and not isinstance(value,bool) and value >= 0:
                totals[key] += value
            else:
                missing[key] += 1
    charges = {key:str(Decimal(totals[key])*Decimal(str(rates[rate]))/Decimal(1000000))
               for key,rate in fields.items()}
    return {"observed_tokens":totals,"missing_rows":missing,"observed_charges":charges,
            "observed_total":str(sum(map(Decimal,charges.values()))),
            "complete":not any(missing.values()),
            "excludes":"Unreported retries, SQL compute, storage and infrastructure"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",required=True)
    p.add_argument("--rates",required=True,help="JSON: currency and chat_input, chat_output, embedding prices per million tokens")
    p.add_argument("--output",required=True)
    a=p.parse_args()
    rates=json.loads(Path(a.rates).read_text())
    for key in ("chat_input","chat_output","embedding"):
        value=Decimal(str(rates[key]))
        if not value.is_finite() or value<0:
            p.error("Rates must be finite and nonnegative")
    result=calculate(json.loads(Path(a.report).read_text())["results"],rates)
    result["currency"]=rates["currency"]
    result["rates"]=rates
    Path(a.output).write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
