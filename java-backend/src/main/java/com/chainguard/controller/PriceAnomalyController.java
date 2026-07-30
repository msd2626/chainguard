package com.chainguard.controller;

import com.chainguard.service.MlClient;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;
import java.util.concurrent.ExecutionException;

@RestController
@RequestMapping("/api/v1/market")
public class PriceAnomalyController {

    private final MlClient mlClient;

    public PriceAnomalyController(MlClient mlClient) {
        this.mlClient = mlClient;
    }

    @GetMapping("/price-anomaly")
    public ResponseEntity<Map<String, Object>> priceAnomaly() {
        try {
            return ResponseEntity.ok(mlClient.priceAnomalyAsync().get());
        } catch (InterruptedException | ExecutionException e) {
            Thread.currentThread().interrupt();
            return ResponseEntity.ok(Map.of("is_anomaly", false, "reason", "monitoring_unavailable"));
        }
    }
}
