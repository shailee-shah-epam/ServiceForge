package com.serviceforge.dto;

import java.util.List;

public class PartsReservationResponse {

    private final Long jobId;
    private final List<PartReservationLineResponse> reservations;

    public PartsReservationResponse(Long jobId, List<PartReservationLineResponse> reservations) {
        this.jobId = jobId;
        this.reservations = reservations;
    }

    public Long getJobId() {
        return jobId;
    }

    public List<PartReservationLineResponse> getReservations() {
        return reservations;
    }
}
