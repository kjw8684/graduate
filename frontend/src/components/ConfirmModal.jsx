import React from 'react';

const ConfirmModal = ({ 
  isOpen, 
  onClose, 
  onConfirm, 
  title, 
  message, 
  confirmText = "예", 
  cancelText = "아니요",
  type = "default" // "delete", "add", "default"
}) => {
  if (!isOpen) return null;

  const getIconAndColors = () => {
    switch (type) {
      case 'delete':
        return {
          icon: '🗑️',
          confirmBg: 'bg-red-500 hover:bg-red-600',
          titleColor: 'text-red-600'
        };
      case 'add':
        return {
          icon: '⭐',
          confirmBg: 'bg-green-500 hover:bg-green-600',
          titleColor: 'text-green-600'
        };
      default:
        return {
          icon: '❓',
          confirmBg: 'bg-blue-500 hover:bg-blue-600',
          titleColor: 'text-blue-600'
        };
    }
  };

  const { icon, confirmBg, titleColor } = getIconAndColors();

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <div className="bg-white rounded-lg shadow-xl max-w-md w-full mx-4 overflow-hidden">
        {/* 헤더 */}
        <div className="px-6 py-4 border-b border-gray-200">
          <div className="flex items-center">
            <span className="text-2xl mr-3">{icon}</span>
            <h3 className={`text-lg font-semibold ${titleColor}`}>
              {title}
            </h3>
          </div>
        </div>
        
        {/* 내용 */}
        <div className="px-6 py-4">
          <p className="text-gray-700 text-sm leading-relaxed">
            {message}
          </p>
        </div>
        
        {/* 버튼 영역 */}
        <div className="px-6 py-4 bg-gray-50 flex justify-end space-x-3">
          <button
            onClick={onClose}
            className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-gray-300 transition"
          >
            {cancelText}
          </button>
          <button
            onClick={() => {
              onConfirm();
              onClose();
            }}
            className={`px-4 py-2 text-sm font-medium text-white rounded-md focus:outline-none focus:ring-2 focus:ring-offset-2 transition ${confirmBg}`}
          >
            {confirmText}
          </button>
        </div>
      </div>
    </div>
  );
};

export default ConfirmModal;
