import api from "./client";

export const getSystemMetrics = async () => {

    const response = await api.get(
        "/monitoring/system"
    );

    return response.data;
};


export const getMonitoringSummary = async () => {

    const response = await api.get(
        "/monitoring/summary"
    );

    return response.data;
};


export const getAgentStatistics = async () => {

    const response = await api.get(
        "/monitoring/agents"
    );

    return response.data;
};


export const getAgentTraces = async () => {

    const response = await api.get(
        "/monitoring/traces?limit=50"
    );

    return response.data;
};