from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RoomRentResult:

    requested_room_rate: float

    eligible_room_rate: float

    room_rent_difference: float

    proportional_factor: float

    proportional_deduction: float


def calculate_room_rent_deduction(
    sum_insured: float,
    room_rent_cap_percent: float,
    explicit_room_cap: float | None,
    selected_room_rate: float,
    associated_charges: float,
) -> RoomRentResult:

    percentage_cap = (
        sum_insured
        * room_rent_cap_percent
        / 100
    )

    if explicit_room_cap is not None:

        eligible_room_rate = min(
            percentage_cap,
            explicit_room_cap,
        )

    else:

        eligible_room_rate = (
            percentage_cap
        )

    if selected_room_rate <= 0:

        raise ValueError(
            "Room rate must be positive."
        )

    if selected_room_rate <= eligible_room_rate:

        return RoomRentResult(
            requested_room_rate=selected_room_rate,
            eligible_room_rate=eligible_room_rate,
            room_rent_difference=0.0,
            proportional_factor=1.0,
            proportional_deduction=0.0,
        )

    factor = (
        eligible_room_rate
        / selected_room_rate
    )

    deduction = (
        associated_charges
        * (1 - factor)
    )

    return RoomRentResult(
        requested_room_rate=selected_room_rate,
        eligible_room_rate=eligible_room_rate,
        room_rent_difference=(
            selected_room_rate
            - eligible_room_rate
        ),
        proportional_factor=factor,
        proportional_deduction=round(
            deduction,
            2,
        ),
    )