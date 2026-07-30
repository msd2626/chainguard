package com.chainguard.dto;

public class WalletRiskResponse {
    private String walletId;
    private Double riskProbability;
    private String riskLevel;
    private String modelUsed;
    private Object signals;

    public WalletRiskResponse() {}

    public WalletRiskResponse(String walletId, Double riskProbability, String riskLevel,
                               String modelUsed, Object signals) {
        this.walletId = walletId;
        this.riskProbability = riskProbability;
        this.riskLevel = riskLevel;
        this.modelUsed = modelUsed;
        this.signals = signals;
    }

    public String getWalletId() { return walletId; }
    public void setWalletId(String walletId) { this.walletId = walletId; }

    public Double getRiskProbability() { return riskProbability; }
    public void setRiskProbability(Double riskProbability) { this.riskProbability = riskProbability; }

    public String getRiskLevel() { return riskLevel; }
    public void setRiskLevel(String riskLevel) { this.riskLevel = riskLevel; }

    public String getModelUsed() { return modelUsed; }
    public void setModelUsed(String modelUsed) { this.modelUsed = modelUsed; }

    public Object getSignals() { return signals; }
    public void setSignals(Object signals) { this.signals = signals; }
}
