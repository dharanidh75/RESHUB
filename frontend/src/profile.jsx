import { Link, useNavigate } from "react-router-dom";
import { useState, useEffect } from "react";
import "./profile.css";
import "./loading.css";
import { api } from "./api";
import { auth } from "./firebase";
import { signOut } from "firebase/auth";

/* ── Skeleton for profile page ──────────────────────────────────────────── */
function ProfileSkeleton() {
  return (
    <div className="app">
      <div className="nav">
        <Link to="/" className="link"><h1 className="title">ResHub</h1></Link>
      </div>
      <div className="profile-wrapper">
        {/* Header skeleton */}
        <div className="profile-header" style={{ gap: 20 }}>
          <div className="skeleton" style={{ width: 80, height: 80, borderRadius: "50%" }} />
          <div style={{ display: "flex", flexDirection: "column", gap: 10, flex: 1 }}>
            <div className="skeleton" style={{ width: 160, height: 20, borderRadius: 6 }} />
            <div className="skeleton" style={{ width: 220, height: 14, borderRadius: 6 }} />
          </div>
        </div>
        {/* Stats skeleton */}
        <div className="profile-stats" style={{ marginTop: 24 }}>
          {[1, 2, 3].map((i) => (
            <div key={i} className="skeleton skeleton-stat" />
          ))}
        </div>
        {/* Info skeleton */}
        <div className="profile-activity" style={{ marginTop: 24 }}>
          <div className="skeleton" style={{ width: 120, height: 18, borderRadius: 6, marginBottom: 16 }} />
          {[180, 220, 160, 140, 200].map((w, i) => (
            <div key={i} className="skeleton skeleton-row" style={{ width: w, height: 14, marginBottom: 10 }} />
          ))}
        </div>
      </div>
    </div>
  );
}

function Profile() {
  const navigate = useNavigate();
  const [profile, setProfile] = useState(null);
  const [stats, setStats]     = useState({ projects: 0, tasksCompleted: 0, activeFolders: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError]     = useState("");

  // Edit Profile Modal States
  const [showEditModal, setShowEditModal] = useState(false);
  const [formData, setFormData] = useState({ name: "" });
  const [picFile, setPicFile] = useState(null);
  const [emailFlow, setEmailFlow] = useState({ newEmail: "", otp: "", step: "input" });
  const [passFlow, setPassFlow] = useState({ currentPass: "", newPass: "", confirmNewPass: "" });
  const [msg, setMsg] = useState({ type: "", text: "" });
  const [saving, setSaving] = useState(false);
  const [activeTab, setActiveTab] = useState("details");
  const [emailOtpCountdown, setEmailOtpCountdown] = useState(0);
  const [deletePassword, setDeletePassword] = useState("");

  useEffect(() => {
    if (emailOtpCountdown <= 0) return;
    const timer = setTimeout(() => {
      setEmailOtpCountdown(emailOtpCountdown - 1);
    }, 1000);
    return () => clearTimeout(timer);
  }, [emailOtpCountdown]);

  useEffect(() => {
    const load = async () => {
      try {
        // Run profile + folders in parallel — was sequential before
        const [me, folders] = await Promise.all([
          api.getProfile(),
          api.getFolders(),
        ]);
        setProfile(me);

        // Fetch all tasks in parallel across folders
        const taskResults = await Promise.allSettled(
          folders.map((f) => api.getTasks(f.id))
        );
        const completedCount = taskResults.reduce((sum, r) => {
          if (r.status !== "fulfilled") return sum;
          return sum + r.value.filter((t) => t.status === "completed" || t.completed === true).length;
        }, 0);

        setStats({
          projects:       folders.length,
          tasksCompleted: completedCount,
          activeFolders:  folders.length,
        });
      } catch (err) {
        setError("Could not load profile: " + err.message);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  const handleSaveProfile = async () => {
    if (!formData.name.trim()) return setMsg({ type: "error", text: "Name cannot be empty." });
    setSaving(true); setMsg({ type: "", text: "" });
    try {
      if (picFile) await api.uploadProfilePic(picFile);
      await api.updateProfile({ name: formData.name.trim() });
      const updatedProfile = await api.getProfile();
      setProfile(updatedProfile);
      setMsg({ type: "success", text: "Profile updated!" });
      setTimeout(() => { setShowEditModal(false); setMsg({ type: "", text: "" }); }, 1500);
    } catch (err) {
      setMsg({ type: "error", text: err.message || "Update failed." });
    } finally { setSaving(false); }
  };

  const handleSendEmailOtp = async () => {
    if (emailOtpCountdown > 0) return;
    if (!emailFlow.newEmail.trim()) return setMsg({ type: "error", text: "Email cannot be empty." });
    setSaving(true); setMsg({ type: "", text: "" });
    try {
      const res = await api.sendEmailOtp(emailFlow.newEmail.trim());
      setEmailFlow({ ...emailFlow, step: "verify" });
      setEmailOtpCountdown(20);
      const otpText = res.otp_simulated ? ` (Simulated OTP: ${res.otp_simulated})` : "";
      setMsg({ type: "success", text: `OTP sent to new email.${otpText}` });
    } catch (err) { setMsg({ type: "error", text: err.message }); }
    finally { setSaving(false); }
  };

  const handleVerifyEmailOtp = async () => {
    if (!emailFlow.otp.trim()) return setMsg({ type: "error", text: "OTP cannot be empty." });
    setSaving(true);
    try {
      await api.verifyEmailOtp(emailFlow.otp.trim(), emailFlow.newEmail.trim());
      setMsg({ type: "success", text: "Email updated successfully!" });
      setEmailFlow({ newEmail: "", otp: "", step: "input" });
      setProfile({ ...profile, email: emailFlow.newEmail.trim() });
    } catch (err) { setMsg({ type: "error", text: err.message }); }
    finally { setSaving(false); }
  };

  const handleChangePassword = async () => {
    if (!passFlow.currentPass || !passFlow.newPass || !passFlow.confirmNewPass) {
      return setMsg({ type: "error", text: "Fill all password fields." });
    }
    if (passFlow.newPass !== passFlow.confirmNewPass) {
      return setMsg({ type: "error", text: "New password and confirmation do not match." });
    }
    setSaving(true);
    try {
      await api.changePassword(passFlow.currentPass, passFlow.newPass);
      setMsg({ type: "success", text: "Password changed successfully!" });
      setPassFlow({ currentPass: "", newPass: "", confirmNewPass: "" });
    } catch (err) { setMsg({ type: "error", text: err.message }); }
    finally { setSaving(false); }
  };

  const handleRemoveProfilePic = async () => {
    if (!confirm("Are you sure you want to remove your profile picture?")) return;
    setSaving(true); setMsg({ type: "", text: "" });
    try {
      await api.deleteProfilePic();
      setProfile({ ...profile, profile_pic_url: null });
      setMsg({ type: "success", text: "Profile picture removed!" });
    } catch (err) {
      setMsg({ type: "error", text: err.message || "Failed to remove profile picture." });
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteAccount = async () => {
    if (!deletePassword) return setMsg({ type: "error", text: "Please enter your password." });
    if (!confirm("Are you absolutely sure you want to permanently delete your account? This action is irreversible.")) return;
    setSaving(true); setMsg({ type: "", text: "" });
    try {
      await api.deleteAccount(deletePassword);
      setMsg({ type: "success", text: "Account deleted successfully. Redirecting..." });
      setTimeout(async () => {
        await signOut(auth);
        navigate("/auth");
      }, 2000);
    } catch (err) {
      setMsg({ type: "error", text: err.message || "Failed to delete account." });
    } finally {
      setSaving(false);
    }
  };

  const handleLogout = async () => { await signOut(auth); navigate("/auth"); };

  if (loading) return <ProfileSkeleton />;

  if (error) {
    return (
      <div className="app">
        <div className="nav"><Link to="/" className="link"><h1 className="title">ResHub</h1></Link></div>
        <div className="profile-wrapper">
          <p style={{ textAlign: "center", padding: "40px", color: "red" }}>{error}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="app">
      <div className="nav">
        <Link to="/" className="link"><h1 className="title">ResHub</h1></Link>
        <Link to="/" style={{ marginLeft: "auto", textDecoration: "none" }}>
          {profile.profile_pic_url ? (
            <img src={api.getProfilePicUrl(profile.id)} alt="Profile" className="nav-profile-avatar" />
          ) : (
            <div className="nav-profile-avatar-fallback">
              {profile.name ? profile.name.charAt(0).toUpperCase() : "?"}
            </div>
          )}
        </Link>
      </div>

      <div className="profile-wrapper" style={{ animation: "fadeSlideUp 0.35s ease" }}>
        <div className="profile-header">
          {profile.profile_pic_url ? (
            <img 
              src={api.getProfilePicUrl(profile.id)} 
              alt="Profile" 
              className="profile-avatar" 
              style={{ objectFit: 'cover' }} 
            />
          ) : (
            <div className="profile-avatar-fallback">
              {profile.name ? profile.name.charAt(0).toUpperCase() : "?"}
            </div>
          )}
          <div className="profile-basic">
            <h2>{profile.name}</h2>
            <p className="email">{profile.email}</p>
          </div>
          <button className="edit-btn" style={{ marginLeft: "auto" }} onClick={() => {
            setFormData({ name: profile.name || "" });
            setPicFile(null);
            setMsg({ type: "", text: "" });
            setActiveTab("details");
            setDeletePassword("");
            setShowEditModal(true);
          }}>
            Edit Profile
          </button>
        </div>

        <div className="profile-stats">
          <div className="stat-card"><h3>{stats.projects}</h3><p>Projects</p></div>
          <div className="stat-card"><h3>{stats.tasksCompleted}</h3><p>Tasks Completed</p></div>
          <div className="stat-card"><h3>{stats.activeFolders}</h3><p>Active Folders</p></div>
        </div>

        <div className="profile-activity">
          <h3>Account Info</h3>
          <ul>
            <li>👤 Name: {profile.name}</li>
            <li>📧 Email: {profile.email}</li>
            <li>📁 Total Folders: {stats.activeFolders}</li>
            <li>✅ Tasks Completed: {stats.tasksCompleted}</li>
          </ul>
        </div>

        <button className="edit-btn" onClick={handleLogout}>Logout</button>
      </div>

       {showEditModal && (
        <div className="modal-backdrop" onClick={() => setShowEditModal(false)}>
          <div className="settings-modal-box" onClick={(e) => e.stopPropagation()}>
            <div className="settings-layout">
              {/* Sidebar Menu */}
              <div className="settings-sidebar">
                <div className="settings-sidebar-header">
                  <h3>Account Settings</h3>
                </div>
                <div className="settings-nav-list">
                  <button 
                    className={`settings-tab-btn ${activeTab === "details" ? "active" : ""}`}
                    onClick={() => { setActiveTab("details"); setMsg({ type: "", text: "" }); }}
                  >
                    👤 Profile Details
                  </button>
                  <button 
                    className={`settings-tab-btn ${activeTab === "email" ? "active" : ""}`}
                    onClick={() => { setActiveTab("email"); setMsg({ type: "", text: "" }); }}
                  >
                    📧 Change Email
                  </button>
                  <button 
                    className={`settings-tab-btn ${activeTab === "security" ? "active" : ""}`}
                    onClick={() => { setActiveTab("security"); setMsg({ type: "", text: "" }); }}
                  >
                    🔑 Security & Pass
                  </button>
                  <button 
                    className={`settings-tab-btn tab-danger ${activeTab === "danger" ? "active" : ""}`}
                    onClick={() => { setActiveTab("danger"); setMsg({ type: "", text: "" }); setDeletePassword(""); }}
                    style={{ color: '#c0392b' }}
                  >
                    ⚠️ Delete Account
                  </button>
                </div>
                <button className="settings-close-btn" onClick={() => setShowEditModal(false)}>
                  Close
                </button>
              </div>

              {/* Main Content Pane */}
              <div className="settings-content-pane">
                <div className="settings-pane-header">
                  <h3>
                    {activeTab === "details" && "Profile Details"}
                    {activeTab === "email" && "Change Email Address"}
                    {activeTab === "security" && "Change Password"}
                    {activeTab === "danger" && "Delete Account"}
                  </h3>
                  <button className="modal-close" onClick={() => setShowEditModal(false)}>✕</button>
                </div>

                {msg.text && (
                  <p className={`settings-msg ${msg.type === "error" ? "error" : "success"}`}>
                    {msg.text}
                  </p>
                )}

                <div className="settings-pane-body">
                  {activeTab === "details" && (
                    <div className="settings-form">
                      <p className="settings-description">Update your personal account display details and avatar image.</p>
                      
                      <div className="avatar-upload-section">
                        <div className="avatar-preview-container">
                          {picFile ? (
                            <img src={URL.createObjectURL(picFile)} alt="Avatar Preview" className="avatar-preview-img" />
                          ) : profile.profile_pic_url ? (
                            <img src={api.getProfilePicUrl(profile.id)} alt="Avatar Preview" className="avatar-preview-img" />
                          ) : (
                            <div className="avatar-preview-fallback">
                              {profile.name ? profile.name.charAt(0).toUpperCase() : "?"}
                            </div>
                          )}
                          <label className="avatar-upload-overlay">
                            <input 
                              type="file" 
                              accept="image/*" 
                              onChange={(e) => setPicFile(e.target.files[0])} 
                              disabled={saving} 
                              style={{ display: 'none' }} 
                            />
                            <span>Upload</span>
                          </label>
                        </div>
                        <div className="avatar-upload-info">
                          <span className="upload-title">Avatar Image</span>
                          <span className="upload-subtitle">Support PNG, JPG, WebP (Max 5MB)</span>
                          {picFile ? (
                            <button 
                              type="button" 
                              onClick={() => setPicFile(null)} 
                              className="remove-avatar-btn"
                            >
                              Cancel Selection
                            </button>
                          ) : (
                            profile.profile_pic_url && (
                              <button 
                                type="button" 
                                onClick={handleRemoveProfilePic} 
                                disabled={saving}
                                className="remove-avatar-btn"
                              >
                                Remove Photo
                              </button>
                            )
                          )}
                        </div>
                      </div>

                      <div className="settings-input-group">
                        <label className="settings-label">Display Name</label>
                        <input 
                          type="text" 
                          className="modal-input" 
                          value={formData.name} 
                          onChange={(e) => setFormData({ name: e.target.value })} 
                          disabled={saving} 
                          placeholder="Enter your name"
                        />
                      </div>
                      
                      <button className="settings-action-btn" onClick={handleSaveProfile} disabled={saving}>
                        {saving ? "Saving Changes..." : "Save Profile Details"}
                      </button>
                    </div>
                  )}

                  {activeTab === "email" && (
                    <div className="settings-form">
                      <p className="settings-description">Update the email address associated with your account. A verification OTP will be sent to the new email address.</p>
                      
                      <div className="settings-input-group">
                        <label className="settings-label">Current Email</label>
                        <input 
                          type="text" 
                          className="modal-input disabled-input" 
                          value={profile.email} 
                          disabled 
                        />
                      </div>

                      {emailFlow.step === "input" ? (
                        <div className="settings-form-step">
                          <div className="settings-input-group">
                            <label className="settings-label">New Email Address</label>
                            <input 
                              type="email" 
                              className="modal-input" 
                              placeholder="new.email@example.com" 
                              value={emailFlow.newEmail} 
                              onChange={(e) => setEmailFlow({ ...emailFlow, newEmail: e.target.value })} 
                              disabled={saving} 
                            />
                          </div>
                          <button 
                            className="settings-action-btn" 
                            onClick={handleSendEmailOtp} 
                            disabled={saving || emailOtpCountdown > 0}
                            style={{ marginTop: '16px', background: emailOtpCountdown > 0 ? '#a0b6bb' : '#2b6777', cursor: emailOtpCountdown > 0 ? 'not-allowed' : 'pointer' }}
                          >
                            {saving ? "Sending OTP..." : emailOtpCountdown > 0 ? `Resend OTP in ${emailOtpCountdown}s` : "Send Verification OTP"}
                          </button>
                        </div>
                      ) : (
                        <div className="settings-form-step">
                          <div className="settings-input-group">
                            <label className="settings-label">Enter Verification OTP</label>
                            <input 
                              type="text" 
                              className="modal-input" 
                              placeholder="123456" 
                              value={emailFlow.otp} 
                              onChange={(e) => setEmailFlow({ ...emailFlow, otp: e.target.value })} 
                              disabled={saving} 
                            />
                            <div className="otp-resend-container" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                              <button 
                                type="button" 
                                className="otp-resend-link-btn" 
                                onClick={() => {
                                  setEmailFlow({ ...emailFlow, step: "input", otp: "" });
                                  setMsg({ type: "", text: "" });
                                }}
                                style={{ color: '#c0392b', textDecoration: 'underline', background: 'none', border: 'none', cursor: 'pointer', fontSize: '11.5px', padding: 0 }}
                              >
                                ← Change entered email
                              </button>
                              {emailOtpCountdown > 0 ? (
                                <span className="otp-resend-countdown">Resend code in {emailOtpCountdown}s</span>
                              ) : (
                                <button className="otp-resend-link-btn" onClick={handleSendEmailOtp} disabled={saving}>
                                  Resend Code
                                </button>
                              )}
                            </div>
                          </div>
                          <button className="settings-action-btn" onClick={handleVerifyEmailOtp} disabled={saving}>
                            {saving ? "Verifying OTP..." : "Verify & Update Email"}
                          </button>
                        </div>
                      )}
                    </div>
                  )}

                  {activeTab === "security" && (
                    <div className="settings-form">
                      <p className="settings-description">Update your password configuration to ensure secure credentials.</p>
                      
                      <div className="settings-input-group">
                        <label className="settings-label">Current Password</label>
                        <input 
                          type="password" 
                          className="modal-input" 
                          value={passFlow.currentPass} 
                          onChange={(e) => setPassFlow({ ...passFlow, currentPass: e.target.value })} 
                          disabled={saving} 
                          placeholder="••••••••"
                          autoComplete="new-password"
                        />
                      </div>
                      
                      <div className="settings-input-group">
                        <label className="settings-label">New Password</label>
                        <input 
                          type="password" 
                          className="modal-input" 
                          value={passFlow.newPass} 
                          onChange={(e) => setPassFlow({ ...passFlow, newPass: e.target.value })} 
                          disabled={saving} 
                          placeholder="••••••••"
                          autoComplete="new-password"
                        />
                      </div>

                      <div className="settings-input-group">
                        <label className="settings-label">Confirm New Password</label>
                        <input 
                          type="password" 
                          className="modal-input" 
                          value={passFlow.confirmNewPass || ""} 
                          onChange={(e) => setPassFlow({ ...passFlow, confirmNewPass: e.target.value })} 
                          disabled={saving} 
                          placeholder="••••••••"
                          autoComplete="new-password"
                        />
                      </div>

                      <button className="settings-action-btn" onClick={handleChangePassword} disabled={saving}>
                        {saving ? "Updating Password..." : "Update Password"}
                      </button>
                    </div>
                  )}

                  {activeTab === "danger" && (
                    <div className="settings-form">
                      <p className="settings-description" style={{ color: '#c0392b', fontWeight: 500 }}>
                        Warning: This action is permanent and cannot be undone. All of your folders, notes, resources, and history will be deleted.
                      </p>
                      
                      <div className="settings-input-group">
                        <label className="settings-label">Confirm Password</label>
                        <input 
                          type="password" 
                          className="modal-input" 
                          value={deletePassword} 
                          onChange={(e) => setDeletePassword(e.target.value)} 
                          disabled={saving} 
                          placeholder="Enter your password to confirm"
                          autoComplete="new-password"
                        />
                      </div>

                      <button 
                        className="settings-action-btn" 
                        onClick={handleDeleteAccount} 
                        disabled={saving || !deletePassword}
                        style={{ background: '#c0392b' }}
                      >
                        {saving ? "Deleting Account..." : "Permanently Delete My Account"}
                      </button>
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default Profile;