# Project brief: Media Mix Modeling & Spend Planner

Audience Intelligence on media, pricing and sales data for a fictional home-care brand, Aquaveil.

## Business context

Aquaveil sells detergents, dishwash and surface cleaners across India through kirana stores, supermarkets and quick-commerce apps. It spends about ₹80 crore a year on TV, YouTube, Instagram, retail media on marketplaces and quick-commerce apps, outdoor hoardings and product sampling. Every agency reports its own ROI, and their claims add up to more sales than the brand made. With user-level tracking fading under privacy rules, the media budget is still set by copying last year's split.

## Problem statement

Build a Bayesian media mix model (MMM) from scratch. It must estimate how much each channel adds to weekly sales after accounting for price, promotions, distribution, seasonality, festivals and competitor activity, including how long each channel's effect lasts (carry-over) and where extra spend stops paying back (saturation). Use it to plan next year's spend across channels for the most incremental sales, with uncertainty ranges the marketing head can trust.

## Goal

Deliver a live MMM service and spend-planning dashboard showing each channel's contribution, ROI and response curve, and the best spend plan for any total budget.

Minimum success criteria:

- Out-of-sample MAPE ≤ 10% on the last 12 weeks, with convergence diagnostics passed. Channel ROI estimates agree with available lift-test results.
- The planner shows the incremental sales of the recommended plan vs. the current plan at the same budget, with uncertainty.

## Objectives

1. **Schema and data design.** Document the weekly modelling dataset and its sources: sales by zone, media spend and impressions, price and promotions, distribution, competitor activity, festival calendar and macro factors. Cover granularity, relationships and lags, draw an ER diagram, and flag commercially sensitive fields.
2. **Data sourcing.** Search for suitable datasets (public sources, government open-data portals and academic repositories) with weekly sales, media spend by channel, and price, promotion and seasonality drivers. Document each source, its licence, size, time span and gaps, and map it to the schema.
3. **Data validation and quality.**
4. **EDA and feature engineering.**
5. **Modelling.**
6. **Planning, MLOps and hosting.**
7. **Business readout.**

## Deliverables

GitHub repo with regular commits, data dictionary, architecture diagram and ER diagram, data-sourcing note and data-quality report, model card, Dockerfile, live API and dashboard URLs, and a 10–12 slide weekly progress deck.
