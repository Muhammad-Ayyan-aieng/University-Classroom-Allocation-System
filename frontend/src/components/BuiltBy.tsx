import logo from '../assets/aether-nova-logo.svg'

export default function BuiltBy() {
  return (
    <footer className="built-by">
      <img src={logo} alt="" width={34} height={20} />
      <span>
        Built by <strong>Aether Nova</strong>
      </span>
    </footer>
  )
}
