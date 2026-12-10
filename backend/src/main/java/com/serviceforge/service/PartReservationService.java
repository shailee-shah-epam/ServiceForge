package com.serviceforge.service;

import java.util.List;

import org.springframework.stereotype.Service;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.dto.ReservePartsRequest;
import com.serviceforge.exception.InvalidReservationException;
import com.serviceforge.exception.UnknownPartException;
import com.serviceforge.model.Part;
import com.serviceforge.model.PartReservation;
import com.serviceforge.model.ReservationResult;

/**
 * Feature 2 — Parts Stock and Job Reservations. All stock and reservation mutation stays in
 * {@link MockDataStore}; this service only delegates.
 */
@Service
public class PartReservationService {

    private final MockDataStore dataStore;

    public PartReservationService(MockDataStore dataStore) {
        this.dataStore = dataStore;
    }

    public Part getPart(Long partId) {
        requirePositive(partId, "partId");
        return dataStore.findPart(partId).orElseThrow(() -> new UnknownPartException(partId));
    }

    public ReservationResult reserveParts(Long jobId, ReservePartsRequest request) {
        requirePositive(jobId, "jobId");
        return dataStore.reservePartsAtomically(jobId, request == null ? null : request.getReservations());
    }

    public List<PartReservation> getJobReservations(Long jobId) {
        requirePositive(jobId, "jobId");
        return dataStore.getReservationsForJob(jobId);
    }

    private static void requirePositive(Long id, String name) {
        if (id == null || id <= 0) {
            throw new InvalidReservationException(name + " must be a positive integer");
        }
    }
}
