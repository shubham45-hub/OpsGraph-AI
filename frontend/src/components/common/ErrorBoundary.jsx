import { Component } from "react";

export default class ErrorBoundary extends Component {
  state = {
    failed: false
  };

  static getDerivedStateFromError() {
    return {
      failed: true
    };
  }

  componentDidCatch(error, info) {
    console.error(error, info);
  }

  render() {
    if (this.state.failed) {
      return (
        <div className="panel">
          <h2>Something went wrong.</h2>

          <button
            className="btn-primary mt-4"
            onClick={() => window.location.reload()}
          >
            Reload application
          </button>
        </div>
      );
    }

    return this.props.children;
  }
}