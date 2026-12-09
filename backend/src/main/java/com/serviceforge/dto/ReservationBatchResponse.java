package com.serviceforge.dto;

import java.util.List;

public class ReservationBatchResponse {

    private final Long jobId;
    private final List<ReservationLineResponse> reservations;

    public ReservationBatchResponse(Long jobId, List<ReservationLineResponse> reservations) {
        this.jobId = jobId;
        this.reservations = reservations;
    }

    public Long getJobId() {
        return jobId;
    }

    public List<ReservationLineResponse> getReservations() {
        return reservations;
    }
}
