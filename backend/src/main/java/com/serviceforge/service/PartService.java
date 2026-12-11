package com.serviceforge.service;

import org.springframework.stereotype.Service;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.model.Part;

@Service
public class PartService {

    private final MockDataStore store;

    public PartService(MockDataStore store) {
        this.store = store;
    }

    public Part findPart(Long id) {
        return store.findPart(id)
                .orElseThrow(() -> new IllegalArgumentException("No part with id " + id));
    }
}
