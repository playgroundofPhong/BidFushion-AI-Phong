"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/hooks/use-auth";
import apiClient from "@/lib/api-client";
import type { UserResponse, UserStatus, UserRole } from "@/lib/types";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/alert";
import { Loader2, CheckCircle2, XCircle, Ban, Users } from "lucide-react";
import { Paginated } from "@/components/paginated";

function statusBadge(status: UserStatus) {
  const map: Record<UserStatus, { label: string; className: string }> = {
    waiting: { label: "Chờ duyệt", className: "bg-yellow-100 text-yellow-800 border-yellow-200" },
    active: { label: "Hoạt động", className: "bg-green-100 text-green-800 border-green-200" },
    deactive: { label: "Vô hiệu hóa", className: "bg-red-100 text-red-800 border-red-200" },
  };
  const cfg = map[status];
  return (
    <Badge variant="outline" className={cfg.className}>
      {cfg.label}
    </Badge>
  );
}

function roleBadge(role: UserRole) {
  const map: Record<UserRole, { label: string; className: string }> = {
    admin: { label: "Quản trị", className: "bg-purple-100 text-purple-800 border-purple-200" },
    member: { label: "Thành viên", className: "bg-blue-100 text-blue-800 border-blue-200" },
  };
  const cfg = map[role];
  return (
    <Badge variant="outline" className={cfg.className}>
      {cfg.label}
    </Badge>
  );
}

function UserTable({
  users,
  loading,
  showActions,
  onApprove,
  onReject,
  onDeactivate,
  actionLoading,
}: {
  users: UserResponse[];
  loading: boolean;
  showActions: boolean;
  onApprove?: (id: string) => void;
  onReject?: (id: string) => void;
  onDeactivate?: (id: string) => void;
  actionLoading: string | null;
}) {
  if (loading) {
    return (
      <div className="flex items-center justify-center py-12">
        <Loader2 className="size-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (users.length === 0) {
    return (
      <div className="flex items-center justify-center py-12 text-muted-foreground">
        Không có người dùng nào.
      </div>
    );
  }

  return (
    <Paginated items={users}>
      {(rows) => (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Họ tên</TableHead>
              <TableHead>Email</TableHead>
              <TableHead>Vai trò</TableHead>
              <TableHead>Trạng thái</TableHead>
              {showActions && <TableHead className="text-right">Thao tác</TableHead>}
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((u) => (
              <TableRow key={u.id}>
                <TableCell className="font-medium">{u.full_name}</TableCell>
                <TableCell>{u.email}</TableCell>
                <TableCell>{roleBadge(u.role)}</TableCell>
                <TableCell>{statusBadge(u.status)}</TableCell>
                {showActions && (
                  <TableCell className="text-right">
                    <div className="flex items-center justify-end gap-2">
                      {u.status === "waiting" && (
                        <>
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={actionLoading === u.id}
                            onClick={() => onApprove?.(u.id)}
                            className="text-green-600 border-green-200 hover:bg-green-50"
                          >
                            {actionLoading === u.id ? (
                              <Loader2 className="size-3 animate-spin" />
                            ) : (
                              <CheckCircle2 className="size-3" />
                            )}
                            Duyệt
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={actionLoading === u.id}
                            onClick={() => onReject?.(u.id)}
                            className="text-red-600 border-red-200 hover:bg-red-50"
                          >
                            <XCircle className="size-3" />
                            Từ chối
                          </Button>
                        </>
                      )}
                      {u.status === "active" && (
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={actionLoading === u.id}
                          onClick={() => onDeactivate?.(u.id)}
                          className="text-orange-600 border-orange-200 hover:bg-orange-50"
                        >
                          <Ban className="size-3" />
                          Vô hiệu hóa
                        </Button>
                      )}
                    </div>
                  </TableCell>
                )}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </Paginated>
  );
}

export default function AdminUsersPage() {
  const router = useRouter();
  const { isAdmin, isAuthenticated } = useAuth();
  const queryClient = useQueryClient();

  useEffect(() => {
    if (isAuthenticated && !isAdmin) {
      router.replace("/dashboard");
    }
  }, [isAuthenticated, isAdmin, router]);

  const allUsersQuery = useQuery<UserResponse[]>({
    queryKey: ["admin", "users"],
    queryFn: async () => {
      const { data } = await apiClient.get("/users", {
        params: { page: 1, page_size: 100 },
      });
      return data;
    },
    enabled: isAdmin,
  });

  const pendingUsersQuery = useQuery<UserResponse[]>({
    queryKey: ["admin", "users", "pending"],
    queryFn: async () => {
      const { data } = await apiClient.get("/users/pending");
      return data;
    },
    enabled: isAdmin,
  });

  const approveMutation = useMutation({
    mutationFn: (id: string) => apiClient.post(`/users/${id}/approve`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "users"] });
    },
  });

  const rejectMutation = useMutation({
    mutationFn: (id: string) => apiClient.post(`/users/${id}/reject`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "users"] });
    },
  });

  const deactivateMutation = useMutation({
    mutationFn: (id: string) => apiClient.post(`/users/${id}/deactivate`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "users"] });
    },
  });

  const loadingId =
    approveMutation.isPending
      ? (approveMutation.variables as string)
      : rejectMutation.isPending
        ? (rejectMutation.variables as string)
        : deactivateMutation.isPending
          ? (deactivateMutation.variables as string)
          : null;

  if (!isAdmin) {
    return (
      <div className="flex items-center justify-center py-12">
        <Loader2 className="size-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center gap-3">
        <Users className="size-6" />
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            Quản lý người dùng
          </h1>
          <p className="text-muted-foreground">
            Phê duyệt, từ chối hoặc vô hiệu hóa tài khoản người dùng.
          </p>
        </div>
      </div>

      <Tabs defaultValue="all">
        <TabsList>
          <TabsTrigger value="all">
            Tất cả người dùng
            {allUsersQuery.data && (
              <Badge variant="secondary" className="ml-2">
                {allUsersQuery.data.length}
              </Badge>
            )}
          </TabsTrigger>
          <TabsTrigger value="pending">
            Chờ phê duyệt
            {pendingUsersQuery.data && pendingUsersQuery.data.length > 0 && (
              <Badge variant="secondary" className="ml-2 bg-yellow-100 text-yellow-800">
                {pendingUsersQuery.data.length}
              </Badge>
            )}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="all">
          <Card>
            <CardHeader>
              <CardTitle>Tất cả người dùng</CardTitle>
              <CardDescription>
                Danh sách tất cả người dùng trong hệ thống.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {allUsersQuery.isError && (
                <Alert className="border-destructive/50 bg-destructive/10 text-destructive text-sm p-3 mb-4">
                  Không thể tải danh sách người dùng.
                </Alert>
              )}
              <UserTable
                users={allUsersQuery.data || []}
                loading={allUsersQuery.isLoading}
                showActions={true}
                onApprove={(id) => approveMutation.mutate(id)}
                onReject={(id) => rejectMutation.mutate(id)}
                onDeactivate={(id) => deactivateMutation.mutate(id)}
                actionLoading={loadingId}
              />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="pending">
          <Card>
            <CardHeader>
              <CardTitle>Người dùng chờ phê duyệt</CardTitle>
              <CardDescription>
                Những người dùng mới đăng ký và cần được phê duyệt.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {pendingUsersQuery.isError && (
                <Alert className="border-destructive/50 bg-destructive/10 text-destructive text-sm p-3 mb-4">
                  Không thể tải danh sách.
                </Alert>
              )}
              <UserTable
                users={pendingUsersQuery.data || []}
                loading={pendingUsersQuery.isLoading}
                showActions={true}
                onApprove={(id) => approveMutation.mutate(id)}
                onReject={(id) => rejectMutation.mutate(id)}
                onDeactivate={(id) => deactivateMutation.mutate(id)}
                actionLoading={loadingId}
              />
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
