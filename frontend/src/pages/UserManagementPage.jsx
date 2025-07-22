// frontend/src/pages/UserManagementPage.jsx
import React, { useState, useEffect } from "react";
import { getUsers, createUser, updateUser, deleteUser } from "../services/api";
import { useAuth } from "../hooks/useAuth.jsx";
import {
  FiPlus,
  FiEdit2,
  FiTrash2,
  FiSave,
  FiX,
  FiUser,
  FiShield,
  FiEye,
  FiSettings,
} from "react-icons/fi";
import "./UserManagementPage.css";

const UserManagementPage = () => {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [editingUser, setEditingUser] = useState(null);
  const [confirmDelete, setConfirmDelete] = useState(null);
  const auth = useAuth();

  // Form state for creating/editing users
  const [formData, setFormData] = useState({
    username: "",
    password: "",
    role: "investigator",
  });

  useEffect(() => {
    fetchUsers();
  }, []);

  const fetchUsers = async () => {
    try {
      setLoading(true);
      const response = await getUsers();
      setUsers(response.data);
      setError("");
    } catch (err) {
      setError("Failed to load users");
      console.error("Error fetching users:", err);
    } finally {
      setLoading(false);
    }
  };

  const handleCreateUser = async (e) => {
    e.preventDefault();
    if (!formData.username || !formData.password) {
      setError("Username and password are required");
      return;
    }

    try {
      await createUser(formData);
      setShowCreateForm(false);
      setFormData({ username: "", password: "", role: "investigator" });
      fetchUsers();
      setError("");
    } catch (err) {
      setError(err.response?.data?.message || "Failed to create user");
    }
  };

  const handleUpdateUser = async (e) => {
    e.preventDefault();
    if (!editingUser || !formData.username) {
      setError("Username is required");
      return;
    }

    try {
      const updateData = {
        username: formData.username,
        role: formData.role,
      };
      // Only include password if it's provided
      if (formData.password) {
        updateData.password = formData.password;
      }

      await updateUser(editingUser.id, updateData);
      setEditingUser(null);
      setFormData({ username: "", password: "", role: "investigator" });
      fetchUsers();
      setError("");
    } catch (err) {
      setError(err.response?.data?.message || "Failed to update user");
    }
  };

  const handleDeleteUser = async (userId) => {
    try {
      await deleteUser(userId);
      setConfirmDelete(null);
      fetchUsers();
      setError("");
    } catch (err) {
      setError(err.response?.data?.message || "Failed to delete user");
    }
  };

  const startEdit = (user) => {
    setEditingUser(user);
    setFormData({
      username: user.username,
      password: "",
      role: user.role,
    });
    setShowCreateForm(false);
  };

  const cancelEdit = () => {
    setEditingUser(null);
    setFormData({ username: "", password: "", role: "investigator" });
  };

  const cancelCreate = () => {
    setShowCreateForm(false);
    setFormData({ username: "", password: "", role: "investigator" });
  };

  const getRoleDisplay = (role) => {
    const roleMap = {
      admin: {
        label: "Security Operations Manager",
        description:
          "Full system access, user management, camera configuration",
        icon: <FiShield className="role-icon admin" />,
      },
      investigator: {
        label: "Security Investigator/Analyst",
        description: "Incident review, video analysis, report generation",
        icon: <FiEye className="role-icon investigator" />,
      },
    };
    return roleMap[role] || { label: role, description: "", icon: <FiUser /> };
  };

  if (loading) {
    return (
      <div className="user-management-page">
        <div className="loading-container">
          <div className="loading-spinner"></div>
          <p>Loading users...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="user-management-page">
      <div className="page-header">
        <h1>
          <FiSettings className="page-icon" />
          User Management
        </h1>
        <p className="page-description">
          Manage system users and their access levels. Assign roles based on
          security responsibilities.
        </p>
        <button
          className="btn btn-primary"
          onClick={() => setShowCreateForm(true)}
          disabled={showCreateForm || editingUser}
        >
          <FiPlus /> Add New User
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {/* Create User Form */}
      {showCreateForm && (
        <div className="user-form-card">
          <div className="form-header">
            <h3>Create New User</h3>
            <button className="btn btn-ghost" onClick={cancelCreate}>
              <FiX />
            </button>
          </div>
          <form onSubmit={handleCreateUser}>
            <div className="form-group">
              <label htmlFor="username">Username</label>
              <input
                type="text"
                id="username"
                value={formData.username}
                onChange={(e) =>
                  setFormData({ ...formData, username: e.target.value })
                }
                placeholder="Enter username"
                required
              />
            </div>
            <div className="form-group">
              <label htmlFor="password">Password</label>
              <input
                type="password"
                id="password"
                value={formData.password}
                onChange={(e) =>
                  setFormData({ ...formData, password: e.target.value })
                }
                placeholder="Enter secure password"
                required
              />
            </div>
            <div className="form-group">
              <label htmlFor="role">Role</label>
              <select
                id="role"
                value={formData.role}
                onChange={(e) =>
                  setFormData({ ...formData, role: e.target.value })
                }
              >
                <option value="investigator">
                  Security Investigator/Analyst
                </option>
                <option value="admin">Security Operations Manager</option>
              </select>
              <div className="role-description">
                {getRoleDisplay(formData.role).description}
              </div>
            </div>
            <div className="form-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={cancelCreate}
              >
                Cancel
              </button>
              <button type="submit" className="btn btn-primary">
                <FiSave /> Create User
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Users List */}
      <div className="users-grid">
        {users.map((user) => (
          <div key={user.id} className="user-card">
            {editingUser && editingUser.id === user.id ? (
              /* Edit Form */
              <form onSubmit={handleUpdateUser} className="edit-form">
                <div className="form-group">
                  <label>Username</label>
                  <input
                    type="text"
                    value={formData.username}
                    onChange={(e) =>
                      setFormData({ ...formData, username: e.target.value })
                    }
                    required
                  />
                </div>
                <div className="form-group">
                  <label>New Password (optional)</label>
                  <input
                    type="password"
                    value={formData.password}
                    onChange={(e) =>
                      setFormData({ ...formData, password: e.target.value })
                    }
                    placeholder="Leave blank to keep current password"
                  />
                </div>
                <div className="form-group">
                  <label>Role</label>
                  <select
                    value={formData.role}
                    onChange={(e) =>
                      setFormData({ ...formData, role: e.target.value })
                    }
                    disabled={user.id === auth.user?.id}
                  >
                    <option value="investigator">
                      Security Investigator/Analyst
                    </option>
                    <option value="admin">Security Operations Manager</option>
                  </select>
                </div>
                <div className="form-actions">
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={cancelEdit}
                  >
                    <FiX /> Cancel
                  </button>
                  <button type="submit" className="btn btn-primary">
                    <FiSave /> Save Changes
                  </button>
                </div>
              </form>
            ) : (
              /* User Display */
              <>
                <div className="user-header">
                  <div className="user-info">
                    <div className="user-name">
                      <FiUser className="user-icon" />
                      {user.username}
                      {user.id === auth.user?.id && (
                        <span className="current-user-badge">You</span>
                      )}
                    </div>
                    <div className="user-role">
                      {getRoleDisplay(user.role).icon}
                      <div className="role-details">
                        <div className="role-title">
                          {getRoleDisplay(user.role).label}
                        </div>
                        <div className="role-desc">
                          {getRoleDisplay(user.role).description}
                        </div>
                      </div>
                    </div>
                  </div>
                  <div className="user-actions">
                    <button
                      className="btn btn-ghost btn-sm"
                      onClick={() => startEdit(user)}
                      disabled={editingUser || showCreateForm}
                      title="Edit user"
                    >
                      <FiEdit2 />
                    </button>
                    <button
                      className="btn btn-ghost btn-sm btn-danger"
                      onClick={() => setConfirmDelete(user)}
                      disabled={
                        user.id === auth.user?.id ||
                        editingUser ||
                        showCreateForm
                      }
                      title="Delete user"
                    >
                      <FiTrash2 />
                    </button>
                  </div>
                </div>
                <div className="user-permissions">
                  <h4>Access Permissions:</h4>
                  <ul>
                    {user.role === "admin" ? (
                      <>
                        <li>✅ Manage camera feeds and settings</li>
                        <li>✅ Monitor system health and statistics</li>
                        <li>✅ Create and manage user accounts</li>
                        <li>✅ Review incidents and generate reports</li>
                      </>
                    ) : (
                      <>
                        <li>✅ Review flagged incidents</li>
                        <li>✅ Analyze video clips (original + annotated)</li>
                        <li>✅ Search and filter incidents</li>
                        <li>❌ System administration</li>
                      </>
                    )}
                  </ul>
                </div>
              </>
            )}
          </div>
        ))}
      </div>

      {users.length === 0 && !loading && (
        <div className="empty-state">
          <FiUser className="empty-icon" />
          <h3>No Users Found</h3>
          <p>Create your first user to get started.</p>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {confirmDelete && (
        <div className="modal-overlay">
          <div className="modal-content">
            <h3>Confirm Delete</h3>
            <p>
              Are you sure you want to delete user{" "}
              <strong>{confirmDelete.username}</strong>? This action cannot be
              undone.
            </p>
            <div className="modal-actions">
              <button
                className="btn btn-secondary"
                onClick={() => setConfirmDelete(null)}
              >
                Cancel
              </button>
              <button
                className="btn btn-danger"
                onClick={() => handleDeleteUser(confirmDelete.id)}
              >
                <FiTrash2 /> Delete User
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default UserManagementPage;
