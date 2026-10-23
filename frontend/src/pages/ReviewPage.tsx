import React from "react";
import {
  Plus,
  Folder,
  ArrowUpRight,
  ChevronRight,
  Shield,
  Search,
  FileText,
  CheckCircle2,
  ClipboardCheck,
  LoaderCircle,
  ArchiveRestore,
  Trash2,
  Archive,
  Moon,
  Sun,
  Monitor,
  Check,
  Upload,
  Network,
  MessageSquare,
  History,
} from "lucide-react";
import {
  api,
  statusName,
  type Bootstrap,
  type Overview,
  type Space,
  type Doc,
  type Chat,
} from "../api";
import { PageHeader, Empty, DocumentTable, Avatar } from "../ui";
type Props = {
  isAdmin: boolean;
  reviewTab: string;
  setReviewTab: (v: string) => void;
  overview: Overview;
  requests: {
    id: string;
    title: string;
    user: string;
    reason: string;
    status: string;
  }[];
  showDoc: (id: string) => void;
  decision: (id: string, approve: boolean, kind?: string) => void;
};
export default function ReviewPage({
  isAdmin,
  reviewTab,
  setReviewTab,
  overview,
  requests,
  showDoc,
  decision,
}: Props) {
  return (
    <>
      <PageHeader
        eyebrow={isAdmin ? "企业协作" : "我的资料"}
        title={isAdmin ? "审核与申请" : "提交记录"}
        description={
          isAdmin
            ? "确认知识的质量，也照顾每一份使用需要。"
            : "管理员审核通过后，资料会进入企业知识库。"
        }
      />
      <div className="tabs">
        <button
          className={reviewTab === "documents" ? "selected" : ""}
          onClick={() => setReviewTab("documents")}
        >
          资料审核<span>{overview.pending}</span>
        </button>
        <button
          className={reviewTab === "requests" ? "selected" : ""}
          onClick={() => setReviewTab("requests")}
        >
          使用申请
        </button>
      </div>
      {reviewTab === "documents" ? (
        <div className="review-list">
          {overview.documents
            .filter((d) => d.status === "pending" || d.status === "rejected")
            .map((d) => (
              <div className="review-card" key={d.id}>
                <div className="file-symbol">
                  <FileText size={22} />
                </div>
                <div className="review-info">
                  <h3>{d.title}</h3>
                  <p>
                    {d.uploader} · {d.characters} 字 · {statusName[d.status]}
                  </p>
                </div>
                <button className="secondary" onClick={() => showDoc(d.id)}>
                  查看内容
                </button>
                {isAdmin && d.status === "pending" && (
                  <>
                    <button
                      className="text-button"
                      onClick={() => decision(d.id, false)}
                    >
                      拒绝
                    </button>
                    <button
                      className="primary"
                      onClick={() => decision(d.id, true)}
                    >
                      通过
                    </button>
                  </>
                )}
              </div>
            ))}
          {!overview.documents.some(
            (d) => d.status === "pending" || d.status === "rejected",
          ) && (
            <Empty
              icon={<CheckCircle2 size={32} />}
              title="全部处理妥当"
              text="有新的资料提交时，会出现在这里。"
            />
          )}
        </div>
      ) : (
        <div className="review-list">
          {requests.map((r) => (
            <div key={r.id} className="review-card">
              <div className="review-info">
                <h3>{r.title}</h3>
                <p>
                  {r.user} · {r.reason}
                </p>
                <span className="badge">{statusName[r.status]}</span>
              </div>
              {isAdmin && r.status === "pending" && (
                <>
                  <button
                    className="secondary"
                    onClick={() => decision(r.id, false, "requests")}
                  >
                    拒绝
                  </button>
                  <button
                    className="primary"
                    onClick={() => decision(r.id, true, "requests")}
                  >
                    批准使用
                  </button>
                </>
              )}
            </div>
          ))}
          {!requests.length && (
            <Empty
              icon={<ClipboardCheck size={32} />}
              title="暂无使用申请"
              text="查阅员的下载、复制和导出申请会显示在这里。"
            />
          )}
        </div>
      )}
    </>
  );
}
