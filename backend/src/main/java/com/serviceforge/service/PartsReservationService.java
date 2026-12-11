package com.serviceforge.service;

import java.util.HashSet;
import java.util.List;
import java.util.Set;

import org.springframework.stereotype.Service;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.dto.PartLineRequest;
import com.serviceforge.model.PartReservation;

@Service
public class PartsReservationService {

    private final MockDataStore store;

    public PartsReservationService(MockDataStore store) {
        this.store = store;
    }

    public List<PartReservation> reserve(Long jobId, List<PartLineRequest> lines) {
        // Check 1 (part of body validation): reject duplicate partIds before touching the store.
        Set<Long> seen = new HashSet<>();
        for (PartLineRequest line : lines) {
            if (!seen.add(line.getPartId())) {
                throw new InvalidReservationException(
                        "Duplicate partId " + line.getPartId() + " in request");
            }
        }
        return store.reserveParts(jobId, lines);
    }
}
