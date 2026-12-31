// WebSocket connection to the relay: login, reconnects and frame dispatch.

const REPLACED = 4001;
const LOGIN_FAILED = 4003;

export class Connection {
  /** @param signNonce (nonce) => {user, sig}; @param onFrame async frame handler; @param onState state callback */
  constructor({ signNonce, onFrame, onState }) {
    Object.assign(this, { signNonce, onFrame, onState });
    this.state = 'connecting';
    this.attempts = 0;
    this.queue = Promise.resolve();
  }

  connect() {
    clearTimeout(this.timer);
    this.setState('connecting');
    const scheme = location.protocol === 'https:' ? 'wss' : 'ws';
    const socket = new WebSocket(`${scheme}://${location.host}/chat/ws`);
    this.socket = socket;

    socket.onmessage = ({ data }) => {
      const frame = JSON.parse(data);
      if (frame.type === 'challenge') {
        socket.send(JSON.stringify({ type: 'login', ...this.signNonce(frame.nonce) }));
        return;
      }
      if (frame.type === 'ready') {
        this.attempts = 0;
        this.setState('online');
      }
      // One frame at a time, so messages are saved in the order they arrive
      this.queue = this.queue.then(() => this.onFrame(frame)).catch((error) => console.error(error));
    };

    socket.onclose = ({ code }) => {
      if (this.socket !== socket) return;
      if (code === REPLACED) return this.setState('replaced');
      if (code === LOGIN_FAILED) return this.setState('rejected');
      this.setState('offline');
      const delay = Math.min(1000 * 2 ** this.attempts++, 15000);
      this.timer = setTimeout(() => this.connect(), delay);
    };
  }

  /** Returns false when offline. */
  send(frame) {
    if (this.state !== 'online' || this.socket.readyState !== WebSocket.OPEN) return false;
    this.socket.send(JSON.stringify(frame));
    return true;
  }

  setState(state) {
    this.state = state;
    this.onState(state);
  }
}
