"""
Sample companies for initial data setup
This module provides a list of well-known companies for demonstration
"""

SAMPLE_COMPANIES = [
    {
        "symbol": "AAPL",
        "name": "Apple Inc.",
        "sector": "Technology",
        "industry": "Consumer Electronics",
        "description": "Apple Inc. designs, manufactures, and markets smartphones, personal computers, tablets, wearables, and accessories worldwide."
    },
    {
        "symbol": "MSFT",
        "name": "Microsoft Corporation",
        "sector": "Technology",
        "industry": "Software—Infrastructure",
        "description": "Microsoft Corporation develops, licenses, and supports software, services, devices, and solutions worldwide."
    },
    {
        "symbol": "GOOGL",
        "name": "Alphabet Inc.",
        "sector": "Communication Services",
        "industry": "Internet Content & Information",
        "description": "Alphabet Inc. provides online advertising services in the United States, Europe, the Middle East, Africa, the Asia-Pacific, Canada, and Latin America."
    },
    {
        "symbol": "AMZN",
        "name": "Amazon.com, Inc.",
        "sector": "Consumer Cyclical",
        "industry": "Internet Retail",
        "description": "Amazon.com, Inc. engages in the retail sale of consumer products and subscriptions in North America and internationally."
    },
    {
        "symbol": "TSLA",
        "name": "Tesla, Inc.",
        "sector": "Consumer Cyclical",
        "industry": "Auto Manufacturers",
        "description": "Tesla, Inc. designs, develops, manufactures, leases, and sells electric vehicles, and energy generation and storage systems worldwide."
    },
    {
        "symbol": "JPM",
        "name": "JPMorgan Chase & Co.",
        "sector": "Financial Services",
        "industry": "Banks—Diversified",
        "description": "JPMorgan Chase & Co. operates as a financial services company worldwide."
    },
    {
        "symbol": "JNJ",
        "name": "Johnson & Johnson",
        "sector": "Healthcare",
        "industry": "Drug Manufacturers—General",
        "description": "Johnson & Johnson researches and develops, manufactures, and sells a range of products in the health care field worldwide."
    },
    {
        "symbol": "V",
        "name": "Visa Inc.",
        "sector": "Financial Services",
        "industry": "Credit Services",
        "description": "Visa Inc. operates as a payments technology company worldwide."
    },
    {
        "symbol": "PG",
        "name": "The Procter & Gamble Company",
        "sector": "Consumer Defensive",
        "industry": "Household & Personal Products",
        "description": "The Procter & Gamble Company provides branded consumer packaged goods to consumers in North and Latin America, Europe, the Asia Pacific, Greater China, India, the Middle East, and Africa."
    },
    {
        "symbol": "UNH",
        "name": "UnitedHealth Group Incorporated",
        "sector": "Healthcare",
        "industry": "Healthcare Plans",
        "description": "UnitedHealth Group Incorporated operates as a diversified health care company in the United States."
    }
]

def get_sample_companies():
    """Return list of sample companies"""
    return SAMPLE_COMPANIES

def get_company_by_symbol(symbol: str):
    """Get company information by symbol"""
    for company in SAMPLE_COMPANIES:
        if company["symbol"] == symbol:
            return company
    return None
