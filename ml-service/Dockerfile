FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY graph_generator.py graph_features.py fallback_model.py price_anomaly.py .
RUN python fallback_model.py

# GNN model is optional — build with --build-arg INSTALL_GNN=true to
# include torch/torch_geometric and train the real GNN into the image.
ARG INSTALL_GNN=false
COPY requirements-gnn.txt gnn_model.py* ./
RUN if [ "$INSTALL_GNN" = "true" ]; then \
      pip install --no-cache-dir -r requirements-gnn.txt && python gnn_model.py; \
    fi

COPY app.py .

EXPOSE 5000
CMD ["gunicorn", "-b", "0.0.0.0:5000", "-w", "1", "--timeout", "60", "app:app"]
