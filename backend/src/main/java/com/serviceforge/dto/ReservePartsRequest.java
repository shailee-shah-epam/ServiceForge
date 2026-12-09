package com.serviceforge.dto;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;

import java.util.List;

public class ReservePartsRequest {

    @Valid
    @NotEmpty
    private List<ReservationLineRequest> reservations;

    public List<ReservationLineRequest> getReservations() {
        return reservations;
    }

    public void setReservations(List<ReservationLineRequest> reservations) {
        this.reservations = reservations;
    }
}
