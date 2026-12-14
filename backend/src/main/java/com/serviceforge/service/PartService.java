package com.serviceforge.service;

import java.util.List;
import java.util.Locale;

import org.springframework.stereotype.Service;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.dto.PartResponse;
import com.serviceforge.dto.PartStockResponse;
import com.serviceforge.model.Part;

@Service
public class PartService {

    private final MockDataStore dataStore;

    public PartService(MockDataStore dataStore) {
        this.dataStore = dataStore;
    }

    public List<PartResponse> getParts(String search) {
        String term = search == null ? "" : search.trim().toLowerCase(Locale.ROOT);
        return dataStore.inStockLock(() -> dataStore.getAllParts().stream()
                .filter(p -> term.isEmpty()
                        || p.getName().toLowerCase(Locale.ROOT).contains(term)
                        || p.getSku().toLowerCase(Locale.ROOT).contains(term))
                .map(this::toResponse)
                .toList());
    }

    public PartStockResponse getPartStock(Long partId) {
        return dataStore.inStockLock(() -> dataStore.findPart(partId)
                .map(p -> new PartStockResponse(p.getId(), p.getQuantityAvailable(), p.getQuantityReserved()))
                .orElseThrow(() -> new ResourceNotFoundException("No part with id " + partId)));
    }

    private PartResponse toResponse(Part part) {
        return new PartResponse(part.getId(), part.getName(), part.getSku(),
                part.getQuantityAvailable(), part.getQuantityReserved());
    }
}
