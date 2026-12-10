package com.serviceforge.dto;

import java.util.List;

public class ReservePartsRequest {

    private List<ReservationLineRequest> reservations;

    public List<ReservationLineRequest> getReservations() {
        return reservations;
    }

    public void setReservations(List<ReservationLineRequest> reservations) {
        this.reservations = reservations;
    }
}
