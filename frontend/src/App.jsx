import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Layout from './Layout'
import Home from './pages/Home'
import CategoryPage from './pages/CategoryPage'
import Login from './components/Login'
import Register from './components/Register'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        {/* Layout wraps all shopping pages — header and footer stay constant */}
        <Route element={<Layout />}>
          <Route index element={<Home />} />
          <Route path="/category/:slug" element={<CategoryPage />} />
        </Route>

        {/* Auth pages — standalone, no shared layout */}
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
      </Routes>
    </BrowserRouter>
  )
}
