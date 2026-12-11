"""Financial helpers."""


def calculate_emi(principal: float, annual_rate: float, tenure_months: int) -> float:
    """Equated Monthly Instalment: EMI = P * r * (1+r)^n / ((1+r)^n - 1), r = annual_rate / 12 / 100."""
    if tenure_months <= 0:
        raise ValueError("tenure_months must be greater than 0")
    if annual_rate == 0:
        return round(principal / tenure_months, 2)
    r = annual_rate / 12 / 100
    growth = (1 + r) ** tenure_months
    emi = principal * r * growth / (growth - 1)
    return round(emi, 2)
