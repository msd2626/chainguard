package com.chainguard.service;

import io.github.resilience4j.circuitbreaker.annotation.CircuitBreaker;
import io.github.resilience4j.retry.annotation.Retry;
import io.github.resilience4j.timelimiter.annotation.TimeLimiter;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestTemplate;

import java.util.Map;
import java.util.concurrent.CompletableFuture;

/**
 * Talks to the Python ML microservice (wallet risk + price anomaly).
 *
 * Wrapped in resilience4j so a slow/unavailable ML service doesn't take
 * the whole API down — wallet-risk calls fall back to a conservative
 * "UNKNOWN / needs manual review" response rather than an error, and
 * price-anomaly calls simply report "monitoring unavailable" instead of
 * crashing the endpoint.
 */
@Component
public class MlClient {

    private final RestTemplate restTemplate;

    @Value("${chainguard.ml-service.url:http://localhost:5000}")
    private String mlServiceBaseUrl;

    @Value("${chainguard.ml-service.api-key:CHANGE_ME_LOCAL_DEV_KEY}")
    private String mlServiceApiKey;

    public MlClient(RestTemplate restTemplate) {
        this.restTemplate = restTemplate;
    }

    private HttpHeaders authedJsonHeaders() {
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("X-Internal-Api-Key", mlServiceApiKey);
        return headers;
    }

    @CircuitBreaker(name = "mlService", fallbackMethod = "walletRiskFallback")
    @Retry(name = "mlService")
    @TimeLimiter(name = "mlService")
    @SuppressWarnings("unchecked")
    public CompletableFuture<Map<String, Object>> walletRiskAsync(String walletId) {
        return CompletableFuture.supplyAsync(() -> {
            Map<String, Object> body = Map.of("wallet_id", walletId);
            return restTemplate.postForObject(
                    mlServiceBaseUrl + "/wallet-risk",
                    new HttpEntity<>(body, authedJsonHeaders()),
                    Map.class
            );
        });
    }

    private CompletableFuture<Map<String, Object>> walletRiskFallback(String walletId, Throwable t) {
        return CompletableFuture.completedFuture(Map.of(
                "wallet_id", walletId,
                "risk_probability", -1.0,
                "risk_level", "UNKNOWN_NEEDS_MANUAL_REVIEW",
                "model_used", "NONE_ML_SERVICE_DOWN",
                "signals", Map.of()
        ));
    }

    @CircuitBreaker(name = "mlService", fallbackMethod = "priceAnomalyFallback")
    @Retry(name = "mlService")
    @TimeLimiter(name = "mlService")
    @SuppressWarnings("unchecked")
    public CompletableFuture<Map<String, Object>> priceAnomalyAsync() {
        return CompletableFuture.supplyAsync(() ->
                restTemplate.exchange(
                        mlServiceBaseUrl + "/price-anomaly",
                        org.springframework.http.HttpMethod.GET,
                        new HttpEntity<>(authedJsonHeaders()),
                        Map.class
                ).getBody()
        );
    }

    private CompletableFuture<Map<String, Object>> priceAnomalyFallback(Throwable t) {
        return CompletableFuture.completedFuture(Map.of(
                "is_anomaly", false,
                "reason", "monitoring_unavailable"
        ));
    }
}
