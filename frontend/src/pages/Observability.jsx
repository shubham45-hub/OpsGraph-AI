import {
    useEffect,
    useState
} from "react";

import {
    Activity,
    Cpu,
    Brain,
    Database,
    HardDrive,
    Clock
} from "lucide-react";

import {
    BarChart,
    Bar,
    XAxis,
    YAxis,
    Tooltip,
    ResponsiveContainer
} from "recharts";

import {
    getSystemMetrics,
    getMonitoringSummary,
    getAgentStatistics,
    getAgentTraces
} from "../api/monitoringApi";


function MetricCard({
    title,
    value,
    icon: Icon
}) {

    return (
        <div className="
            rounded-xl border
            border-slate-700
            bg-slate-900 p-5
        ">

            <div className="
                flex items-center
                justify-between
            ">

                <p className="text-slate-400">
                    {title}
                </p>

                <Icon
                    size={20}
                    className="text-blue-400"
                />

            </div>

            <h2 className="
                mt-3 text-3xl
                font-bold text-white
            ">
                {value}
            </h2>

        </div>
    );
}


export default function Observability() {

    const [system, setSystem] = useState({});

    const [summary, setSummary] = useState({});

    const [agents, setAgents] = useState([]);

    const [traces, setTraces] = useState([]);

    const [error, setError] = useState("");

    const [loading, setLoading] = useState(true);


    useEffect(() => {

        let active = true;

        let timer;

        async function loadMetrics() {

            try {

                const [
                    systemData,
                    summaryData,
                    agentData,
                    traceData
                ] = await Promise.all([

                    getSystemMetrics(),

                    getMonitoringSummary(),

                    getAgentStatistics(),

                    getAgentTraces()

                ]);

                if (!active) return;

                setSystem(systemData);

                setSummary(summaryData);

                setAgents(agentData);

                setTraces(traceData);

                setError("");

            } catch {

                if (active) {

                    setError(
                        "Unable to refresh monitoring data."
                    );

                }

            } finally {

                if (active) {

                    setLoading(false);

                    timer = setTimeout(
                        loadMetrics,
                        15000
                    );

                }

            }

        }

        loadMetrics();

        return () => {

            active = false;

            clearTimeout(timer);

        };

    }, []);


    if (loading) {

        return (
            <div className="p-6">
                Loading observability metrics...
            </div>
        );

    }


    return (

        <div className="
            min-h-screen bg-slate-950
            p-6 text-white
        ">

            <h1 className="
                mb-2 text-3xl font-bold
            ">
                Observability Center
            </h1>

            <p className="
                mb-6 text-slate-400
            ">
                Monitor AI agents and system performance
            </p>

            {error && (

                <div className="
                    mb-4 rounded-lg
                    bg-red-900 p-3
                ">
                    {error}
                </div>

            )}

            <div className="
                grid grid-cols-1 gap-4
                md:grid-cols-2
                xl:grid-cols-3
            ">

                <MetricCard
                    title="CPU Usage"
                    value={
                        system.cpu_percent != null
                            ? `${system.cpu_percent}%`
                            : "N/A"
                    }
                    icon={Cpu}
                />

                <MetricCard
                    title="Memory Usage"
                    value={
                        system.memory_percent != null
                            ? `${system.memory_percent}%`
                            : "N/A"
                    }
                    icon={Database}
                />

                <MetricCard
                    title="Disk Usage"
                    value={
                        system.disk_percent != null
                            ? `${system.disk_percent}%`
                            : "N/A"
                    }
                    icon={HardDrive}
                />

                <MetricCard
                    title="API Requests"
                    value={
                        summary.api_requests ?? "N/A"
                    }
                    icon={Activity}
                />

                <MetricCard
                    title="LLM Requests"
                    value={
                        summary.llm_calls ?? "N/A"
                    }
                    icon={Brain}
                />

                <MetricCard
                    title="Average LLM Latency"
                    value={
                        summary.average_llm_seconds != null
                            ? `${summary.average_llm_seconds}s`
                            : "N/A"
                    }
                    icon={Clock}
                />

                <MetricCard
                    title="Reported Tokens"
                    value={
                        summary.reported_tokens ?? "N/A"
                    }
                    icon={Brain}
                />

                <MetricCard
                    title="RAG Cache Hit Rate"
                    value={
                        summary.cache_hit_percent != null
                            ? `${summary.cache_hit_percent}%`
                            : "N/A"
                    }
                    icon={Database}
                />

                <MetricCard
                    title="Backend Process Memory"
                    value={
                        system.process_memory_mb != null
                            ? `${system.process_memory_mb} MB`
                            : "N/A"
                    }
                    icon={Cpu}
                />

            </div>


            <div className="
                mt-6 rounded-xl
                bg-slate-900 p-5
            ">

                <h2 className="
                    mb-4 text-xl font-semibold
                ">
                    Agent Execution Latency (ms)
                </h2>

                <ResponsiveContainer
                    width="100%"
                    height={300}
                >

                    <BarChart data={agents}>

                        <XAxis dataKey="agent" />

                        <YAxis />

                        <Tooltip />

                        <Bar
                            dataKey="average_ms"
                            fill="#818cf8"
                        />

                    </BarChart>

                </ResponsiveContainer>

            </div>


            <div className="
                mt-6 overflow-x-auto
                rounded-xl bg-slate-900 p-5
            ">

                <h2 className="
                    mb-4 text-xl font-semibold
                ">
                    Recent Agent Executions
                </h2>

                <table className="
                    w-full text-left text-sm
                ">

                    <thead>

                        <tr className="
                            border-b border-slate-700
                        ">

                            <th className="p-3">Agent</th>

                            <th className="p-3">Incident</th>

                            <th className="p-3">Duration</th>

                            <th className="p-3">Status</th>

                            <th className="p-3">Time</th>

                        </tr>

                    </thead>

                    <tbody>

                        {traces.map(trace => (

                            <tr
                                key={trace.id}
                                className="
                                    border-b
                                    border-slate-800
                                "
                            >

                                <td className="p-3">
                                    {trace.agent_name}
                                </td>

                                <td className="p-3">
                                    {trace.incident_id}
                                </td>

                                <td className="p-3">
                                    {trace.duration_ms} ms
                                </td>

                                <td className="p-3">
                                    {trace.status}
                                </td>

                                <td className="p-3">

                                    {new Date(
                                        trace.created_at
                                    ).toLocaleString()}

                                </td>

                            </tr>

                        ))}

                    </tbody>

                </table>

            </div>

        </div>

    );

}