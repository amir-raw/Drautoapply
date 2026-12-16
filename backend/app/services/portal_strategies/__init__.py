"""Portal Strategies Package — ATS-specific navigation playbooks."""
from .base_strategy import BasePortalStrategy
from .workday_strategy import WorkdayStrategy
from .greenhouse_strategy import GreenhouseStrategy
from .lever_strategy import LeverStrategy
from .icims_strategy import ICIMSStrategy
from .interfolio_strategy import InterfolioStrategy
from .peopleadmin_strategy import PeopleAdminStrategy
from .higheredjobs_strategy import HigherEdJobsStrategy


def get_strategy(portal_url: str) -> BasePortalStrategy:
    """Return the appropriate portal strategy based on URL signature."""
    url = portal_url.lower()
    if "myworkdayjobs.com" in url or "workday.com" in url:
        return WorkdayStrategy()
    elif "boards.greenhouse.io" in url or "greenhouse.io" in url:
        return GreenhouseStrategy()
    elif "jobs.lever.co" in url or "lever.co" in url:
        return LeverStrategy()
    elif "icims.com" in url:
        return ICIMSStrategy()
    elif "interfolio.com" in url:
        return InterfolioStrategy()
    elif "peopleadmin.com" in url or "pageuppeople.com" in url or "hrms." in url:
        return PeopleAdminStrategy()
    elif "higheredjobs.com" in url:
        return HigherEdJobsStrategy()
    # Default: generic strategy (delegates to base)
    return BasePortalStrategy()


__all__ = [
    "BasePortalStrategy", "WorkdayStrategy", "GreenhouseStrategy",
    "LeverStrategy", "ICIMSStrategy", "InterfolioStrategy",
    "PeopleAdminStrategy", "HigherEdJobsStrategy", "get_strategy"
]
