FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive

# Copy your environment snapshot
COPY . /tmp/fprime-setup/
WORKDIR /tmp/fprime-setup

# Install system packages from your captured environment
RUN apt-get update && apt-get upgrade -y

# Install essential packages first
RUN apt-get install -y \
    build-essential \
    cmake \
    git \
    python3 \
    python3-pip \
    python3-venv \
    pkg-config \
    libasound2-dev \
    alsa-utils \
    vim \
    curl \
    wget \
    net-tools \
    dselect

# Install your captured system packages
RUN if [ -f "installed-packages.txt" ]; then \
        dpkg --set-selections < installed-packages.txt && \
        apt-get dselect-upgrade -y; \
    fi

# Clean up
RUN apt-get clean && rm -rf /var/lib/apt/lists/*

# Set up your captured environment variables
RUN if [ -f "important-env-vars.txt" ]; then \
        cat important-env-vars.txt >> /etc/environment; \
    fi

# Clone fprime-amsat directly to /root (not in projects subdirectory)
WORKDIR /root
RUN git clone --recursive https://github.com/claradavisb/fprime-amsat-reference.git fprime-amsat && \
    cd fprime-amsat && \
    git checkout USBSoundCard_Transmission_With_Tests && \
    git submodule update --init --recursive

# Copy the amsat-helpers folder to /root level
COPY amsat-helpers /root/amsat-helpers

# Make scripts executable if they exist
RUN if [ -d "/root/amsat-helpers" ]; then \
        find /root/amsat-helpers -name "*.sh" -exec chmod +x {} \; && \
        find /root/amsat-helpers -name "*.py" -exec chmod +x {} \; ; \
    fi

# Create virtual environment INSIDE the fprime project folder
WORKDIR /root/fprime-amsat
RUN python3 -m venv fprime-venv

# Install Python packages from your captured requirements
RUN /bin/bash -c "source fprime-venv/bin/activate && \
    pip install --upgrade pip && \
    if [ -f '/tmp/fprime-setup/requirements.txt' ]; then \
        pip install -r /tmp/fprime-setup/requirements.txt; \
    else \
        pip install fprime-tools fprime-gds; \
    fi"

# Set up shell environment - updated paths for new structure
RUN echo '# FPrime AMSAT Environment' >> /root/.bashrc && \
    echo 'echo "Available directories:"' >> /root/.bashrc && \
    echo 'echo "  - /root/fprime-amsat (F Prime deployment)"' >> /root/.bashrc && \
    echo 'echo "  - /root/amsat-helpers (Direwolf & translator scripts)"' >> /root/.bashrc && \
    echo 'cd /root/fprime-amsat' >> /root/.bashrc && \
    echo 'source fprime-venv/bin/activate' >> /root/.bashrc && \
    echo 'cd CDHDeployment' >> /root/.bashrc

# Copy any additional environment variables from your snapshot
RUN if [ -f "/tmp/fprime-setup/all-environment.txt" ]; then \
        grep -E '^(PYTHONPATH|LD_LIBRARY_PATH|PKG_CONFIG_PATH)=' /tmp/fprime-setup/all-environment.txt >> /root/.bashrc || true; \
    fi

# Build the FPrime project
WORKDIR /root/fprime-amsat/CDHDeployment
RUN /bin/bash -c "source ../fprime-venv/bin/activate && \
    fprime-util generate && \
    fprime-util build"

# Expose the ports your project uses
EXPOSE 5000 50000 8080

# Set working directory to CDHDeployment (where you normally work)
WORKDIR /root/fprime-amsat/CDHDeployment

# Default command
CMD ["/bin/bash"]
