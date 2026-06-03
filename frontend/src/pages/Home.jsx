export default function Home({ onLogout }) {
  return (
    <div style={styles.container}>
      <h1>AI Shopping Platform</h1>
      <p>Welcome! You are logged in.</p>
      <p style={styles.note}>
        Wireframe from design team will be integrated here.
      </p>
      <button style={styles.btn} onClick={onLogout}>Logout</button>
    </div>
  )
}

const styles = {
  container: { maxWidth: 600, margin: '60px auto', padding: 32, textAlign: 'center' },
  note: { color: '#888', fontStyle: 'italic', margin: '20px 0' },
  btn: { padding: '10px 24px', background: '#e53935', color: '#fff', border: 'none', borderRadius: 4, cursor: 'pointer' },
}
