package com.chainguard.model;

import com.chainguard.model.converter.EncryptedStringConverter;
import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "wallet_risk_checks")
public class WalletRiskCheck {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Convert(converter = EncryptedStringConverter.class)
    @Column(length = 500)
    private String walletId; // encrypted at rest — wallet addresses are quasi-identifying

    private Double riskProbability;

    @Enumerated(EnumType.STRING)
    private RiskLevel riskLevel;

    private String modelUsed; // "GNN" or "FALLBACK"
    private String requestedBy;
    private Instant checkedAt;

    public enum RiskLevel { LOW, MEDIUM, HIGH }

    public WalletRiskCheck() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getWalletId() { return walletId; }
    public void setWalletId(String walletId) { this.walletId = walletId; }

    public Double getRiskProbability() { return riskProbability; }
    public void setRiskProbability(Double riskProbability) { this.riskProbability = riskProbability; }

    public RiskLevel getRiskLevel() { return riskLevel; }
    public void setRiskLevel(RiskLevel riskLevel) { this.riskLevel = riskLevel; }

    public String getModelUsed() { return modelUsed; }
    public void setModelUsed(String modelUsed) { this.modelUsed = modelUsed; }

    public String getRequestedBy() { return requestedBy; }
    public void setRequestedBy(String requestedBy) { this.requestedBy = requestedBy; }

    public Instant getCheckedAt() { return checkedAt; }
    public void setCheckedAt(Instant checkedAt) { this.checkedAt = checkedAt; }
}
