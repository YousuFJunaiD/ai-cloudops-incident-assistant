"""Structured output is a data contract, not proof of a correct diagnosis."""

import re
from enum import Enum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
TextItems = Annotated[list[NonBlank], Field(min_length=1, max_length=10)]


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class IncidentType(str, Enum):
    DATABASE_CONNECTIVITY = "DATABASE_CONNECTIVITY"
    HTTP_SERVER_ERROR = "HTTP_SERVER_ERROR"
    API_TIMEOUT = "API_TIMEOUT"
    AUTHENTICATION_FAILURE = "AUTHENTICATION_FAILURE"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    OUT_OF_MEMORY = "OUT_OF_MEMORY"
    RESOURCE_EXHAUSTION = "RESOURCE_EXHAUSTION"
    DNS_FAILURE = "DNS_FAILURE"
    TLS_ERROR = "TLS_ERROR"
    CONFIGURATION_ERROR = "CONFIGURATION_ERROR"
    UNKNOWN = "UNKNOWN"


class Source(str, Enum):
    APPLICATION = "Application"
    SERVER = "Server"
    DATABASE = "Database"
    CLOUD = "Cloud"


class ActionRisk(str, Enum):
    READ_ONLY = "READ_ONLY"
    CHANGE_REQUIRES_REVIEW = "CHANGE_REQUIRES_REVIEW"
    POTENTIALLY_DESTRUCTIVE = "POTENTIALLY_DESTRUCTIVE"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class RecommendedAction(StrictModel):
    description: NonBlank
    risk: ActionRisk
    rationale: NonBlank = Field(description="Why this step helps and any operational risks.")

    @model_validator(mode="after")
    def flag_obvious_changes(self) -> "RecommendedAction":
        # Ignore narrowly defined noun phrases about past/planned changes. For example,
        # "review recent configuration changes" does not instruct a change. Do not
        # ignore a later imperative in the step. Destructive labels are never lowered.
        text = self.description.casefold()
        text = re.sub(
            r"\b(recent|previous|past|planned|proposed|last)\s+"
            r"(?:(?:configuration|deployment|service|database)(?:\s+or\s+configuration)?\s+)?"
            r"(changes?|restarts?|updates?|rollbacks?|deletions?)\b", "", text,
        )
        text = re.sub(r"\b(restart|update|change|drop|delete)\s+(history|logs?|events?|counts?|rate)\b", "", text)
        if re.search(r"\b(delete|drop|truncate|wipe|destroy|erase|format|kill|terminate|rm|mkfs)\b", text):
            self.risk = ActionRisk.POTENTIALLY_DESTRUCTIVE
        elif self.risk == ActionRisk.READ_ONLY and re.search(
            r"\b(restart|reboot|stop|disable|rotate|revoke|grant|chmod|chown|"
            r"scale|increase|change|modify|update|replace|renew|redeploy|rollback)\b", text
        ):
            self.risk = ActionRisk.CHANGE_REQUIRES_REVIEW
        elif self.risk == ActionRisk.CHANGE_REQUIRES_REVIEW:
            # Small models sometimes label a purely observational step as a change
            # because its rationale mentions future remediation. Correct only clear
            # read-only instructions with no mutation/command indicators. Ambiguous
            # wording retains the provider warning; this is not a safety guarantee.
            read_only_start = re.match(r"^(inspect|review|read|examine|observe|compare|check|verify|list)\b", text)
            mutation = re.search(
                r"\b(restart\w*|reboot\w*|stop\w*|disabl\w*|rotat\w*|revok\w*|grant\w*|chmod|chown|"
                r"scal\w*|increas\w*|chang\w*|modif\w*|updat\w*|replac\w*|renew\w*|redeploy\w*|"
                r"rollback\w*|delet\w*|drop\w*|truncat\w*|wip\w*|destroy\w*|eras\w*|format\w*|kill\w*|"
                r"terminat\w*|rm|mkfs|reset\w*|remov\w*|enabl\w*|install\w*|upgrad\w*|deploy\w*|"
                r"run|execut\w*|appl\w*|set|write|writ\w*|edit\w*|adjust\w*|flush\w*|clear\w*|"
                r"purge\w*|migrat\w*|creat\w*|implement\w*|configure|configuring|reconfigur\w*|patch\w*|switch\w*)\b|[;&|`<>]", text,
            )
            if read_only_start and not mutation:
                self.risk = ActionRisk.READ_ONLY
        return self


class IncidentAnalysis(StrictModel):
    incident_type: IncidentType
    severity: Severity
    summary: NonBlank
    observed_evidence: TextItems = Field(description="Exact short quotes copied from the supplied log.")
    probable_root_cause: NonBlank = Field(description="A tentative leading hypothesis, explicitly unconfirmed.")
    possible_root_causes: TextItems = Field(description="Plausible hypotheses, not established facts.")
    missing_information: TextItems = Field(description="Information needed to test hypotheses and assess impact.")
    technical_explanation: NonBlank
    recommended_actions: Annotated[list[RecommendedAction], Field(min_length=1, max_length=10)]
    confidence: Annotated[float, Field(strict=True, ge=0, le=1, allow_inf_nan=False)]
