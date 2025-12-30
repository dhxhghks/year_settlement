import minwon
import pandas as pd
import os

def main():
    df = pd.read_excel("minwon_processed.xlsx", sheet_name = 0)
    df = df[df['repetition_type'] != '자민원']
    # m = minwon.MinwonDataFrame(df, date_column='처리일자', start_date='2024-05-01', end_date='2025-05-01')
    summary = minwon.MinwonSummary(df, start_date='2024-05-01', end_date='2025-05-01')
    summary.create_monthly_ranges()
    summary.create_month_df()

    if os.path.exists("month_df.xlsx"):
        os.remove("month_df.xlsx")

    with pd.ExcelWriter("month_df.xlsx") as writer:
        for idx, start_date, end_date, months, months_label in summary.months_minwon.itertuples():
            df = summary.month_df_dict[idx]
            df.to_excel(writer, sheet_name=months_label)
        
if __name__ == '__main__':
    main()
    
