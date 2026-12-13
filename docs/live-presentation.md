FleetSense – Live Project Presentation

Project: FleetSense – Taxi Operations Analytics Platform
Client: Lanternfield Night Rides
Reporting Period: January 2025 – December 2025
Technology Stack: Python, Pandas, DuckDB, Parquet, SQL, Streamlit
Presentation: Week 4 Project Review

---

Slide 1: Project Introduction

FleetSense – Taxi Operations Analytics Platform

FleetSense is a data analytics project designed to analyze NYC Yellow Taxi trip data for the year 2025.

The project helps understand:

- Taxi trip patterns
- Passenger demand
- Zone-wise performance
- Revenue trends
- Data quality

What to Say:

"Good morning everyone. Today, I am going to present our project, FleetSense. It is a taxi operations analytics platform that uses NYC Yellow Taxi data from January to December 2025. Our goal is to analyze trip patterns, demand, revenue, and data quality."

---

Slide 2: Project Objectives

The main objectives of FleetSense are:

1. Collect and process 12 months of taxi trip data.
2. Clean and validate the collected data.
3. Store structured data in DuckDB.
4. Analyze trip demand and revenue.
5. Compare zone-wise performance.
6. Present insights through an interactive dashboard.

What to Say:

"Our main objective is to convert raw taxi data into useful business insights. We process the data, validate it, analyze important metrics, and display the results through a dashboard."

---

Slide 3: Technology Stack

Technology| Purpose
Python| Data processing and automation
Pandas| Data cleaning and analysis
DuckDB| Data storage and SQL queries
Parquet| Efficient data storage
SQL| Data querying and analysis
Streamlit| Interactive dashboard
Matplotlib| Data visualization
Pytest| Testing

What to Say:

"We used Python for data processing, Pandas for analysis, DuckDB for database operations, SQL for querying, and Streamlit for dashboard development."

---

Slide 4: Project Architecture

Data Flow

1. Raw NYC Yellow Taxi data
2. Data ingestion
3. Parquet storage
4. Data validation and cleaning
5. DuckDB warehouse
6. Analytics and metrics
7. Streamlit dashboard

What to Say:

"This is our project architecture. First, we collect raw taxi data. Then we process and validate it. The cleaned data is stored in DuckDB, and we use it to generate analytics and dashboard visualizations."

---

Slide 5: Data Ingestion

Dataset Information

- Dataset: NYC Yellow Taxi Trip Records
- Period: January 2025 to December 2025
- Total months: 12
- Format: Parquet

Important Data Fields

- Pickup and drop-off datetime
- Passenger count
- Trip distance
- Pickup and drop-off location IDs
- Fare amount
- Tip amount
- Tolls and surcharges
- Total amount

What to Say:

"We collected 12 months of NYC Yellow Taxi trip records. The dataset contains important information such as pickup time, drop-off time, passenger count, trip distance, fare, tips, and total amount."

---

Slide 6: Data Quality and Validation

Validation Results

Description| Records
Total fact trips| 48,722,600
Clean trips| 35,083,364
Quarantine trips| 13,639,236
Clean percentage| 72.01%
Quarantine percentage| 27.99%

Validation Rules

- Missing pickup datetime
- Missing drop-off datetime
- Invalid trip time
- Invalid passenger count
- Invalid trip distance
- Invalid fare amount
- Invalid total amount

Reconciliation

Total Records = Clean Records + Quarantine Records

48,722,600 = 35,083,364 + 13,639,236

Difference: 0 — PASS

What to Say:

"We applied seven data validation rules to identify incorrect records. Valid records were stored in the clean trips table, while invalid records were moved to the quarantine table with reason codes. Our reconciliation check passed with zero difference."

---

Slide 7: Day and Night Demand Analysis

Shift Definitions

- Day Shift: 06:00 AM to 09:59 PM
- Night Shift: 10:00 PM to 05:59 AM

Analysis

We analyze:

- Day and night trip demand
- Trip distribution by shift
- Passenger activity
- Demand patterns

What to Say:

"We divided taxi trips into day and night shifts. This analysis helps us understand when taxi demand is higher and how demand changes throughout the day."

---

Slide 8: Zone Analysis

Objectives

- Analyze pickup zones.
- Compare trip demand across zones.
- Identify high-performing zones.
- Understand zone-wise revenue patterns.

What to Say:

"Zone analysis helps us identify areas with higher taxi demand and revenue. It supports better understanding of geographical performance."

---

Slide 9: Revenue Analysis – CR-1

Revenue Comparison

Metric| Amount
Revenue without tolls and surcharges| $694,361,198.46
Revenue with tolls and surcharges| $910,191,487.79
Additional revenue| $215,830,289.33

Pickup Zones Analyzed: 262

CR-1 Objective

Compare revenue with and without tolls and surcharges by pickup zone.

Tips and MTA tax are excluded from the surcharge calculation and tips are reported separately.

What to Say:

"Our CR-1 requirement focuses on comparing revenue with and without tolls and surcharges. We analyzed 262 pickup zones. The additional revenue from tolls and surcharges is approximately 215.83 million dollars."

---

Slide 10: Dashboard Demonstration

Dashboard Pages

1. App
2. Executive Overview
3. Demand Analysis
4. Zone Analysis
5. Revenue Analysis
6. Data Quality

Live Dashboard

https://fleetsense-taxi-dashboard.streamlit.app/

What to Say:

"This is our interactive Streamlit dashboard. It contains different pages for executive overview, demand analysis, zone analysis, revenue analysis, and data quality. Users can explore the project results through visualizations."

---

Slide 11: Testing and Results

Project Results

- Processed 12 months of taxi data.
- Created clean and quarantine tables.
- Generated monthly validation logs.
- Generated per-rule rejection and revenue summaries.
- Completed data reconciliation with zero difference.
- Developed analytics and dashboard components.

Validation Execution

The validation process completed successfully and populated the clean and quarantine tables.

What to Say:

"We completed the data validation process successfully. The clean and quarantine tables were populated, and monthly validation logs and rule-level summaries were generated. We also verified that the total record count reconciles correctly."

---

Slide 12: Conclusion

Key Outcomes

- Processed 2025 taxi trip data.
- Built a structured data warehouse.
- Implemented data quality checks.
- Analyzed demand and revenue.
- Compared pickup zone performance.
- Developed an interactive dashboard.

Thank You

Thank you!

We are happy to answer your questions.

What to Say:

"To conclude, FleetSense converts raw taxi trip data into meaningful operational insights. It helps understand demand, revenue, zone performance, and data quality. Thank you for your time."

---

Final Presentation Checklist

- [ ] Introduce the project.
- [ ] Explain the objectives.
- [ ] Describe the technology stack.
- [ ] Explain the data pipeline.
- [ ] Present data quality results.
- [ ] Explain day and night demand.
- [ ] Explain zone analysis.
- [ ] Present CR-1 revenue comparison.
- [ ] Demonstrate the live dashboard.
- [ ] Explain the final results.
- [ ] Be ready to answer questions.

Note: Replace or update any figures if the team's final verified results change before the presentation.